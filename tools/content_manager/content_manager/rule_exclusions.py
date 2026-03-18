# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
#
"""Manage rule exclusions in Google SecOps."""

# pylint: disable="g-bool-id-comparison"

import hashlib
import json
import logging
import pathlib
import re
from typing import Any, Literal, Mapping, Sequence

from content_manager.common.custom_exceptions import RuleExclusionConfigError
from google.auth.transport import requests
from google_secops_api.findings_refinements.create_findings_refinement import create_findings_refinement
from google_secops_api.findings_refinements.get_findings_refinement_deployment import get_findings_refinement_deployment
from google_secops_api.findings_refinements.list_findings_refinement_deployments import list_findings_refinement_deployments
from google_secops_api.findings_refinements.list_findings_refinements import list_findings_refinements
from google_secops_api.findings_refinements.update_findings_refinement import update_findings_refinement
from google_secops_api.findings_refinements.update_findings_refinement_deployment import update_refinement_findings_deployment
import pydantic
import ruamel.yaml
import yaml


LOGGER = logging.getLogger()

ROOT_DIR = pathlib.Path(__file__).parent.parent
RULE_EXCLUSIONS_CONFIG_FILE = ROOT_DIR / "rule_exclusions_config.yaml"
RULE_EXCLUSION_TYPES = Literal["DETECTION_EXCLUSION"]  # pylint: disable="invalid-name"
EXCLUSION_APPLICATIONS = Literal["curated_rule_sets", "curated_rules"]  # pylint: disable="invalid-name"

# Use ruamel.yaml to raise an exception if a YAML file contains duplicate keys
ruamel_yaml = ruamel.yaml.YAML(typ="safe")


class ExclusionApplication(pydantic.BaseModel):
  """Class for a detection exclusion application.

  Reference:
  https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/DetectionExclusionApplication
  """

  curated_rule_sets: Sequence[str] | None
  curated_rules: Sequence[str] | None


class RuleExclusion(pydantic.BaseModel):
  """Class for a rule exclusion."""

  name: str
  resource_name: str | None
  type: RULE_EXCLUSION_TYPES
  create_time: str | None
  update_time: str | None
  query: str
  enabled: bool
  archived: bool | None
  deployment_state_update_time: str | None
  exclusion_applications: Mapping[EXCLUSION_APPLICATIONS, Sequence[str] | None]


class RuleExclusionConfigEntry(pydantic.BaseModel):
  """Class for a rule exclusion config file entry."""

  name: str
  resource_name: str | None
  type: RULE_EXCLUSION_TYPES
  create_time: str | None
  update_time: str | None
  query: str
  enabled: bool
  archived: bool | None
  deployment_state_update_time: str | None
  exclusion_applications: Mapping[EXCLUSION_APPLICATIONS, Sequence[str] | None]


class RuleExclusions:
    """Class used to manage rule exclusions in Google SecOps."""

    def __init__(self, rule_exclusions: list[RuleExclusion]):
        """Initialize the RuleExclusions object.
        
        Args:
            rule_exclusions: A list of RuleExclusion objects.
        """
        self.rule_exclusions = rule_exclusions

    @classmethod
    def parse_rule_exclusion(cls, rule_exclusion: Mapping[str, Any]
        ) -> RuleExclusion:
        """Parse a rule exclusion into a RuleExclusion object."""
        return RuleExclusion(**rule_exclusion)

    @classmethod
    def parse_rule_exclusions(cls, rule_exclusions: Sequence[Mapping[str, Any]]
        ) -> list[RuleExclusion]:
        """Parse a list of rule exclusions into a list of RuleExclusion objects."""
        return [cls.parse_rule_exclusion(exclusion) for exclusion in rule_exclusions]

    @classmethod
    def load_rule_exclusion_config(cls, rule_exclusion_config_file: pathlib
        .Path = RULE_EXCLUSIONS_CONFIG_FILE) -> 'RuleExclusions':
        """Load rule exclusion config from file."""
        with open(rule_exclusion_config_file, 'r') as f:
            config_data = ruamel_yaml.load(f)
        
        cls.check_rule_exclusion_config(config_data)
        
        rule_exclusion_entries = [
            RuleExclusionConfigEntry(**exclusion) for exclusion in config_data.get('rule_exclusions', [])
        ]
        
        rule_exclusions = [
            RuleExclusion(
                name=entry.name,
                resource_name=entry.resource_name,
                type=entry.type,
                create_time=entry.create_time,
                update_time=entry.update_time,
                query=entry.query,
                enabled=entry.enabled,
                archived=entry.archived,
                deployment_state_update_time=entry.deployment_state_update_time,
                exclusion_applications=entry.exclusion_applications
            )
            for entry in rule_exclusion_entries
        ]
        
        return cls(rule_exclusions)

    @classmethod
    def extract_rule_exclusion_id_from_resource_name(cls,
        rule_exclusion_resource_name: str) -> str:
        """Extract the rule exclusion ID from a Google Cloud resource name.

    Args:
      rule_exclusion_resource_name: The Google Cloud resource name for the
        rule exclusion. example -
        projects/1234567890123/locations/us/instances/abcdef12-1234-1234-abc9-abcde1234566/findingsRefinements/fr_1172e8f3-7b49-45ad-ad4f-ef19bb794106

    Returns:
      The unique ID for the rule exclusion. Example -
      ru_e05bebd5-1234-410a-1234-4d7d0ee8b55f
    """
        parts = rule_exclusion_resource_name.split('/')
        findings_refinements_index = parts.index('findingsRefinements')
        return parts[findings_refinements_index + 1]

    @classmethod
    def check_rule_exclusion_config(cls, config: Mapping[str, Any]):
        """Check rule exclusion config file for invalid keys."""
        valid_keys = {
            'name', 'resource_name', 'type', 'create_time', 'update_time',
            'query', 'enabled', 'archived', 'deployment_state_update_time',
            'exclusion_applications'
        }
        
        for exclusion in config.get('rule_exclusions', []):
            invalid_keys = set(exclusion.keys()) - valid_keys
            if invalid_keys:
                raise RuleExclusionConfigError(
                    f'Invalid keys in rule exclusion config: {invalid_keys}'
                )

    def dump_rule_exclusion_config(self):
        """Dump the configuration and metadata for a collection of rule exclusions."""
        config_data = {
            'rule_exclusions': [
                {
                    'name': exclusion.name,
                    'resource_name': exclusion.resource_name,
                    'type': exclusion.type,
                    'create_time': exclusion.create_time,
                    'update_time': exclusion.update_time,
                    'query': exclusion.query,
                    'enabled': exclusion.enabled,
                    'archived': exclusion.archived,
                    'deployment_state_update_time': exclusion.deployment_state_update_time,
                    'exclusion_applications': dict(exclusion.exclusion_applications)
                }
                for exclusion in self.rule_exclusions
            ]
        }
        
        with open(RULE_EXCLUSIONS_CONFIG_FILE, 'w') as f:
            ruamel_yaml.dump(config_data, f)

    @classmethod
    def get_remote_rule_exclusions(cls, http_session: requests.
        AuthorizedSession) -> 'RuleExclusions':
        """Retrieve the latest version of all rule exclusions from Google SecOps."""
        refinements = list_findings_refinements(http_session)
        rule_exclusions = cls.parse_rule_exclusions(refinements)
        return cls(rule_exclusions)

    @classmethod
    def update_remote_rule_exclusions(cls, http_session: requests.
        AuthorizedSession, rule_exclusions_config_file: pathlib.Path =
        RULE_EXCLUSIONS_CONFIG_FILE) -> (Mapping[str, Sequence[tuple[str,
        str]]] | None):
        """Update rule exclusions in Google SecOps based on a local config file."""
        local_exclusions = cls.load_rule_exclusion_config(rule_exclusions_config_file)
        remote_exclusions = cls.get_remote_rule_exclusions(http_session)
        
        local_by_name = {ex.name: ex for ex in local_exclusions.rule_exclusions}
        remote_by_name = {ex.name: ex for ex in remote_exclusions.rule_exclusions}
        
        results: Mapping[str, Sequence[tuple[str, str]]] = {
            'created': [],
            'updated': [],
            'deleted': [],
            'unchanged': []
        }
        
        for name, local_exclusion in local_by_name.items():
            if name not in remote_by_name:
                create_findings_refinement(http_session, local_exclusion)
                results['created'].append((name, 'created'))
            else:
                remote_exclusion = remote_by_name[name]
                if cls._exclusion_needs_update(local_exclusion, remote_exclusion):
                    update_findings_refinement(http_session, local_exclusion)
                    results['updated'].append((name, 'updated'))
                else:
                    results['unchanged'].append((name, 'unchanged'))
        
        for name, remote_exclusion in remote_by_name.items():
            if name not in local_by_name:
                results['deleted'].append((name, 'deleted'))
        
        return results if any(results.values()) else None

    @classmethod
    def update_remote_rule_exclusion_state(cls, http_session: requests.
        AuthorizedSession, local_rule_exclusion: RuleExclusion,
        remote_rule_exclusion: RuleExclusion) -> Mapping[str, Any]:
        """Update the deployment state for a rule exclusion based on the configuration of a local rule exclusion and a remote rule exclusion."""
        deployments = list_findings_refinement_deployments(
            http_session, remote_rule_exclusion.resource_name
        )
        
        if not deployments:
            return {'status': 'no_deployment', 'message': 'No deployment found'}
        
        if local_rule_exclusion.enabled != remote_rule_exclusion.enabled:
            update_refinement_findings_deployment(
                http_session,
                remote_rule_exclusion.resource_name,
                {'enabled': local_rule_exclusion.enabled}
            )
            return {'status': 'updated', 'message': 'Deployment state updated'}
        
        return {'status': 'unchanged', 'message': 'Deployment state unchanged'}

    @staticmethod
    def _exclusion_needs_update(local: RuleExclusion, remote: RuleExclusion) -> bool:
        """Check if a rule exclusion needs to be updated."""
        return (
            local.query != remote.query or
            local.enabled != remote.enabled or
            local.archived != remote.archived or
            local.exclusion_applications != remote.exclusion_applications
        )
