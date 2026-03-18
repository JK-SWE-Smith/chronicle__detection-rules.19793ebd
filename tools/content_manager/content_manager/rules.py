# Copyright 2024 Google LLC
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
"""Manage rules in Google SecOps."""

# pylint: disable="g-bool-id-comparison"

import collections
import hashlib
import json
import logging
import pathlib
import re
from typing import Any, List, Mapping, Sequence, Tuple

from content_manager.common.custom_exceptions import DuplicateRuleIdError
from content_manager.common.custom_exceptions import DuplicateRuleNameError
from content_manager.common.custom_exceptions import RuleConfigError
from content_manager.common.custom_exceptions import RuleError
from google.auth.transport import requests
from google_secops_api.rules.create_rule import create_rule
from google_secops_api.rules.get_rule_deployment import get_rule_deployment
from google_secops_api.rules.list_rule_deployments import list_rule_deployments
from google_secops_api.rules.list_rules import list_rules
from google_secops_api.rules.update_rule import update_rule
from google_secops_api.rules.update_rule_deployment import (
    update_rule_deployment,
)
import pydantic
import ruamel.yaml
import yaml

LOGGER = logging.getLogger()

ROOT_DIR = pathlib.Path(__file__).parent.parent
RULES_DIR = ROOT_DIR / "rules"
RULE_CONFIG_FILE = ROOT_DIR / "rule_config.yaml"

# Use ruamel.yaml to raise an exception if a YAML file contains duplicate keys
# (i.e. duplicate rule names)
ruamel_yaml = ruamel.yaml.YAML(typ="safe")


class Rule(pydantic.BaseModel):
  """Data class for a YARA-L rule."""

  name: str
  id: str | None
  resource_name: str | None
  create_time: str | None
  revision_id: str | None
  revision_create_time: str | None
  enabled: bool
  alerting: bool
  archived: bool | None
  archive_time: str | None
  run_frequency: str | None
  type: str | None
  text: str


class RuleConfigEntry(pydantic.BaseModel):
  """Class for a rule config file entry."""

  name: str
  id: str | None
  resource_name: str | None
  create_time: str | None
  revision_id: str | None
  revision_create_time: str | None
  enabled: bool
  alerting: bool
  archived: bool | None
  archive_time: str | None
  run_frequency: str | None
  type: str | None


class Rules:
    """Class used to manage rules."""

    def __init__(self, rules: List[Rule]):
        """Initialize the Rules object with a list of Rule objects."""
        self.rules = rules

    @classmethod
    def parse_rule(cls, rule: Mapping[str, Any]) -> Rule:
        """Parse a rule into a Rule object."""
        return Rule(**rule)

    @classmethod
    def parse_rules(cls, rules: Sequence[Mapping[str, Any]]) -> List[Rule]:
        """Parse a list of rules into a list of Rule objects."""
        return [cls.parse_rule(rule) for rule in rules]

    @classmethod
    def load_rules(cls, rules_dir: pathlib.Path = RULES_DIR, rule_config_file:
        pathlib.Path = RULE_CONFIG_FILE) -> 'Rules':
        """Load rule files and config from disk."""
        config = cls.load_rule_config(rule_config_file, rules_dir)
        rules = []

        if not rules_dir.exists():
            return cls(rules)

        for rule_file in rules_dir.glob("*.yaral"):
            rule_text = rule_file.read_text()
            rule_name = cls.extract_rule_name(rule_file, rule_text)

            if rule_name in config:
                rule_data = dict(config[rule_name])
                rule_data["text"] = rule_text
                rules.append(cls.parse_rule(rule_data))

        return cls(rules)

    @classmethod
    def load_rule_config(cls, rule_config_file: pathlib.Path =
        RULE_CONFIG_FILE, rules_dir: pathlib.Path = RULES_DIR) -> Mapping[str, Any]:
        """Load rule config from file."""
        if not rule_config_file.exists():
            return {}

        with open(rule_config_file, "r") as f:
            return ruamel_yaml.load(f) or {}

    def dump_rules(self, rules_dir: pathlib.Path = RULES_DIR):
        """Dump a list of rules to local files."""
        rules_dir.mkdir(parents=True, exist_ok=True)

        for rule in self.rules:
            rule_name = rule.name
            safe_name = re.sub(r'[^\w\-]', '_', rule_name)
            rule_file = rules_dir / f"{safe_name}.yaral"
            rule_file.write_text(rule.text)

    def dump_rule_config(self, rule_config_file: pathlib.Path = RULE_CONFIG_FILE):
        """Dump the configuration and metadata for a collection of rules."""
        config = {}

        for rule in self.rules:
            rule_dict = rule.model_dump(exclude={"text"})
            config[rule.name] = rule_dict

        with open(rule_config_file, "w") as f:
            ruamel_yaml.dump(config, f)

    @classmethod
    def get_remote_rules(cls, http_session: requests.AuthorizedSession
        ) -> 'Rules':
        """Retrieve the latest version of all rules from Google SecOps."""
        response = list_rules(http_session)
        rules = cls.parse_rules(response.get("rules", []))
        return cls(rules)

    @classmethod
    def compare_rule_text(cls, rule_text_1: str, rule_text_2: str) -> bool:
        """Compare the rule text value of two rules."""
        return rule_text_1.strip() == rule_text_2.strip()

    @classmethod
    def check_for_duplicate_rule_names(cls, rules: List[Rule]):
        """Check for duplicate rule names in a list of rules."""
        names = [rule.name for rule in rules]
        duplicates = [name for name, count in collections.Counter(names).items() if count > 1]

        if duplicates:
            raise DuplicateRuleNameError(f"Duplicate rule names found: {duplicates}")

    @classmethod
    def check_for_duplicate_rule_ids(cls, rules: List[Rule]):
        """Check for duplicate rule ID values in a list of rules."""
        ids = [rule.id for rule in rules if rule.id is not None]
        duplicates = [id_val for id_val, count in collections.Counter(ids).items() if count > 1]

        if duplicates:
            raise DuplicateRuleIdError(f"Duplicate rule IDs found: {duplicates}")

    @classmethod
    def extract_rule_name(cls, rule_file_path: pathlib.Path, rule_text: str
        ) -> str:
        """Extract the rule name from the YARA-L rule."""
        match = re.search(r'rule\s+(\w+)\s*\{', rule_text)
        if match:
            return match.group(1)

        raise RuleConfigError(f"Could not extract rule name from {rule_file_path}")

    @classmethod
    def extract_rule_id_from_resource_name(cls, rule_resource_name: str) -> str:
        """Extract the rule ID from a Google Cloud resource name.

    Args:
      rule_resource_name: The Google Cloud resource name for the rule. Example:
        projects/1234567890123/locations/us/instances/abcdef12-1234-1234-abc9-abcde1234566/rules/ru_e05bebd5-1234-410a-1234-4d7d0ee8b55f

    Returns:
      The unique ID for the rule. Example:
      projects/1234567890123/locations/us/instances/abcdef12-1234-1234-abc9-abcde1234566/rules/ru_e05bebd5-1234-410a-1234-4d7d0ee8b55f
    """
        return rule_resource_name

    @classmethod
    def check_rule_config(cls, config: Mapping[str, Any]):
        """Check rule config file for invalid keys."""
        valid_keys = {
            "name", "id", "resource_name", "create_time", "revision_id",
            "revision_create_time", "enabled", "alerting", "archived",
            "archive_time", "run_frequency", "type"
        }

        for rule_name, rule_config in config.items():
            invalid_keys = set(rule_config.keys()) - valid_keys
            if invalid_keys:
                raise RuleConfigError(
                    f"Invalid keys in rule config for '{rule_name}': {invalid_keys}"
                )

    @classmethod
    def check_rule_settings(cls, rule: Rule):
        """Check a rule for invalid setting combinations."""
        if rule.archived and rule.enabled:
            raise RuleError(
                f"Rule '{rule.name}' cannot be both archived and enabled"
            )

        if rule.archived and rule.alerting:
            raise RuleError(
                f"Rule '{rule.name}' cannot be both archived and have alerting enabled"
            )

    @classmethod
    def update_remote_rules(cls, http_session: requests.AuthorizedSession,
        rules_dir: pathlib.Path = RULES_DIR, rule_config_file: pathlib.Path =
        RULE_CONFIG_FILE) -> (Mapping[str, Sequence[Tuple[str, str]]] | None):
        """Update rules in Google SecOps based on local rule files."""
        local_rules = cls.load_rules(rules_dir, rule_config_file)
        remote_rules = cls.get_remote_rules(http_session)

        results = {
            "created": [],
            "updated": [],
            "deleted": []
        }

        local_rules_by_name = {rule.name: rule for rule in local_rules.rules}
        remote_rules_by_name = {rule.name: rule for rule in remote_rules.rules}

        for name, local_rule in local_rules_by_name.items():
            if name not in remote_rules_by_name:
                create_rule(http_session, local_rule)
                results["created"].append((name, "created"))
            elif not cls.compare_rule_text(local_rule.text, remote_rules_by_name[name].text):
                update_rule(http_session, local_rule)
                results["updated"].append((name, "updated"))

        for name, remote_rule in remote_rules_by_name.items():
            if name not in local_rules_by_name:
                results["deleted"].append((name, "deleted"))

        return results if results else None

    @classmethod
    def update_remote_rule_state(cls, http_session: requests.
        AuthorizedSession, local_rule: Rule, remote_rule: Rule) -> Mapping[
        str, Any]:
        """Update the deployment state for a rule based on the configuration of a local rule and a remote rule."""
        deployment = get_rule_deployment(http_session, remote_rule.id)

        if local_rule.enabled != deployment.get("enabled"):
            deployment["enabled"] = local_rule.enabled
            update_rule_deployment(http_session, remote_rule.id, deployment)

        if local_rule.alerting != deployment.get("alerting"):
            deployment["alerting"] = local_rule.alerting
            update_rule_deployment(http_session, remote_rule.id, deployment)

        return deployment
