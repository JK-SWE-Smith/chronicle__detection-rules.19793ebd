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
"""Manage reference lists in Google SecOps."""

# pylint: disable="g-bool-id-comparison"

import hashlib
import json
import logging
import pathlib
from typing import Any, List, Literal, Mapping, Sequence, Tuple

from content_manager.common.custom_exceptions import ReferenceListConfigError
from google.auth.transport import requests
from google_secops_api.reference_lists.create_reference_list import create_reference_list
from google_secops_api.reference_lists.list_reference_lists import list_reference_lists
from google_secops_api.reference_lists.update_reference_list import update_reference_list
import pydantic
import ruamel.yaml
import yaml


LOGGER = logging.getLogger()

ROOT_DIR = pathlib.Path(__file__).parent.parent
REF_LISTS_DIR = ROOT_DIR / "reference_lists"
REF_LIST_CONFIG_FILE = ROOT_DIR / "reference_list_config.yaml"
REF_LIST_SYNTAX_TYPES = Literal[  # pylint: disable="invalid-name"
    "REFERENCE_LIST_SYNTAX_TYPE_UNSPECIFIED",
    "REFERENCE_LIST_SYNTAX_TYPE_PLAIN_TEXT_STRING",
    "REFERENCE_LIST_SYNTAX_TYPE_REGEX",
    "REFERENCE_LIST_SYNTAX_TYPE_CIDR",
]

# Use ruamel.yaml to raise an exception if a YAML file contains duplicate keys
# (i.e. duplicate reference list names)
ruamel_yaml = ruamel.yaml.YAML(typ="safe")


class ReferenceList(pydantic.BaseModel):
  """Class for a reference list."""

  name: str
  resource_name: str | None
  revision_create_time: str | None
  description: str
  syntax_type: REF_LIST_SYNTAX_TYPES
  entries: Sequence[str | None]
  rules: Sequence[str] | None
  rule_associations_count: int | None


class ReferenceListConfigEntry(pydantic.BaseModel):
  """Class for a reference list config file entry."""

  name: str
  resource_name: str | None
  revision_create_time: str | None
  description: str
  syntax_type: REF_LIST_SYNTAX_TYPES
  rules: Sequence[str] | None
  rule_associations_count: int | None


class ReferenceLists:
    """Class used to manage reference lists."""

    def __init__(self, ref_lists: List[ReferenceList]):
        """Initialize the ReferenceLists object with a list of ReferenceList objects."""
        self.ref_lists = ref_lists

    @classmethod
    def parse_ref_lists(cls, ref_lists: Sequence[Mapping[str, Any]]) -> List[
        ReferenceList]:
        """Parse a list of reference lists into a list of ReferenceList objects."""
        return [ReferenceList(**ref_list) for ref_list in ref_lists]

    @classmethod
    def load_ref_lists(cls, ref_lists_dir: pathlib.Path=REF_LISTS_DIR,
        ref_list_config_file: pathlib.Path=REF_LIST_CONFIG_FILE
        ) ->'ReferenceLists':
        """Load reference list files and config from disk."""
        # Load config
        config = cls.load_ref_list_config(ref_list_config_file)
        
        ref_lists = []
        
        # Load each reference list from its file
        for name, config_entry in config.items():
            file_path = ref_lists_dir / f"{name}.txt"
            if file_path.exists():
                with open(file_path, 'r') as f:
                    entries = [line.strip() for line in f if line.strip()]
            else:
                entries = []
            
            # Create ReferenceList with config and entries
            ref_list_data = {
                'name': name,
                'description': config_entry.get('description', ''),
                'syntax_type': config_entry.get('syntax_type', 'REFERENCE_LIST_SYNTAX_TYPE_PLAIN_TEXT_STRING'),
                'entries': entries,
                'resource_name': config_entry.get('resource_name'),
                'revision_create_time': config_entry.get('revision_create_time'),
                'rules': config_entry.get('rules'),
                'rule_associations_count': config_entry.get('rule_associations_count'),
            }
            ref_lists.append(ReferenceList(**ref_list_data))
        
        return cls(ref_lists)

    @classmethod
    def load_ref_list_config(cls, ref_list_config_file: pathlib.Path=
        REF_LIST_CONFIG_FILE) ->Mapping[str, Any]:
        """Load reference list config from file."""
        with open(ref_list_config_file, 'r') as f:
            config = ruamel_yaml.load(f)
        return config

    @classmethod
    def check_ref_list_config(cls, config: Mapping[str, Any]):
        """Check reference list config file for invalid keys."""
        valid_keys = {'description', 'syntax_type', 'resource_name', 
                      'revision_create_time', 'rules', 'rule_associations_count'}
        
        for name, config_entry in config.items():
            invalid_keys = set(config_entry.keys()) - valid_keys
            if invalid_keys:
                raise ReferenceListConfigError(
                    f"Invalid keys in reference list config for '{name}': {invalid_keys}"
                )

    def dump_ref_lists(self, ref_lists_dir: pathlib.Path=REF_LISTS_DIR):
        """Dump a list of reference lists to local files."""
        ref_lists_dir.mkdir(parents=True, exist_ok=True)
        
        for ref_list in self.ref_lists:
            file_path = ref_lists_dir / f"{ref_list.name}.txt"
            with open(file_path, 'w') as f:
                for entry in ref_list.entries:
                    if entry:
                        f.write(f"{entry}\n")

    def dump_ref_list_config(self):
        """Dump the configuration and metadata for a collection of reference lists."""
        config = {}
        
        for ref_list in self.ref_lists:
            config_entry = {
                'description': ref_list.description,
                'syntax_type': ref_list.syntax_type,
            }
            
            if ref_list.resource_name is not None:
                config_entry['resource_name'] = ref_list.resource_name
            if ref_list.revision_create_time is not None:
                config_entry['revision_create_time'] = ref_list.revision_create_time
            if ref_list.rules is not None:
                config_entry['rules'] = list(ref_list.rules)
            if ref_list.rule_associations_count is not None:
                config_entry['rule_associations_count'] = ref_list.rule_associations_count
            
            config[ref_list.name] = config_entry
        
        with open(REF_LIST_CONFIG_FILE, 'w') as f:
            ruamel_yaml.dump(config, f)

    @classmethod
    def get_remote_ref_lists(cls, http_session: requests.AuthorizedSession
        ) ->'ReferenceLists':
        """Retrieve the latest version of all reference lists from Google SecOps."""
        response = list_reference_lists(http_session)
        ref_lists = cls.parse_ref_lists(response.get('referenceLists', []))
        return cls(ref_lists)

    @classmethod
    def compare_ref_list_content(cls, ref_list_1_entries: Sequence[str |
        None], ref_list_2_entries: Sequence[str | None]) ->bool:
        """Compare the content (entries) of two reference lists."""
        # Filter out None values and compare
        entries_1 = set(entry for entry in ref_list_1_entries if entry is not None)
        entries_2 = set(entry for entry in ref_list_2_entries if entry is not None)
        return entries_1 == entries_2

    @classmethod
    def update_remote_ref_lists(cls, http_session: requests.
        AuthorizedSession, ref_lists_dir: pathlib.Path=REF_LISTS_DIR,
        ref_lists_config_file: pathlib.Path=REF_LIST_CONFIG_FILE) ->(Mapping
        [str, Sequence[Tuple[str, str]]] | None):
        """Update reference lists in Google SecOps based on local files."""
        # Load local reference lists
        local_ref_lists = cls.load_ref_lists(ref_lists_dir, ref_lists_config_file)
        
        # Get remote reference lists
        remote_ref_lists = cls.get_remote_ref_lists(http_session)
        
        # Create a lookup for remote lists by name
        remote_by_name = {rl.name: rl for rl in remote_ref_lists.ref_lists}
        
        created = []
        updated = []
        
        for local_list in local_ref_lists.ref_lists:
            remote_list = remote_by_name.get(local_list.name)
            
            if remote_list is None:
                # Create new reference list
                create_reference_list(http_session, local_list)
                created.append((local_list.name, 'created'))
            else:
                # Check if content is different
                if not cls.compare_ref_list_content(local_list.entries, remote_list.entries):
                    update_reference_list(http_session, local_list)
                    updated.append((local_list.name, 'updated'))
        
        if not created and not updated:
            return None
        
        return {'created': created, 'updated': updated}
