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
"""Manage saved searches in Google SecOps."""

import json
import logging
import pathlib
from typing import Any, Literal

from content_manager.common.custom_exceptions import SavedSearchConfigError
from google.auth.transport import requests
from google_secops_api.saved_searches.create_saved_search import create_saved_search
from google_secops_api.saved_searches.list_saved_searches import list_saved_searches
from google_secops_api.saved_searches.update_saved_search import update_saved_search
import pydantic
import ruamel.yaml


LOGGER = logging.getLogger()

ROOT_DIR = pathlib.Path(__file__).parent.parent
SAVED_SEARCH_CONFIG_FILE = ROOT_DIR / "saved_search_config.yaml"
SHARING_MODES = Literal["MODE_SHARED_WITH_CUSTOMER"]  # pylint: disable="invalid-name"

# Use ruamel.yaml to raise an exception if a YAML file contains duplicate keys
ruamel_yaml = ruamel.yaml.YAML()
ruamel_yaml.default_flow_style = False


class SavedSearch(pydantic.BaseModel):
  """Class for a saved search."""

  name: str
  resource_name: str | None
  query_id: str | None
  user_id: str | None
  create_time: str | None
  update_time: str | None
  description: str | None
  query: str
  sharing_mode: SHARING_MODES | None
  query_type: str | None
  placeholder_names: list[str] | None
  placeholder_descriptions: list[str] | None


class SavedSearchConfigEntry(pydantic.BaseModel):
  """Class for a saved search config file entry."""

  name: str
  resource_name: str | None
  query_id: str | None
  user_id: str | None
  create_time: str | None
  update_time: str | None
  description: str | None
  query: str
  sharing_mode: SHARING_MODES | None
  query_type: str | None
  placeholder_names: list[str] | None
  placeholder_descriptions: list[str] | None


class SavedSearches:
    """Class used to manage saved searches in Google SecOps."""

    def __init__(self, saved_searches: list[SavedSearch]):
        """Initialize SavedSearches with a list of SavedSearch objects."""
        self.saved_searches = saved_searches

    @classmethod
    def parse_saved_search(cls, saved_search: dict[str, Any]) -> SavedSearch:
        """Parse a saved search into a SavedSearch object."""
        return SavedSearch(**saved_search)

    @classmethod
    def parse_saved_searches(cls, saved_searches: list[dict[str, Any]]) -> list[
        SavedSearch]:
        """Parse a list of saved searches into a list of SavedSearch objects."""
        return [cls.parse_saved_search(ss) for ss in saved_searches]

    @classmethod
    def load_saved_search_config(cls, saved_search_config_file: pathlib.
        Path=SAVED_SEARCH_CONFIG_FILE) -> 'SavedSearches':
        """Load saved search config from file."""
        with open(saved_search_config_file, 'r', encoding='utf-8') as f:
            config = ruamel_yaml.load(f)

        if config is None:
            config = {}

        # Check the config for valid keys
        cls.check_saved_search_config(config)

        # Parse each saved search entry
        saved_searches = []
        if 'saved_searches' in config:
            for entry in config['saved_searches']:
                cls.check_saved_search_config(entry)
                saved_search_entry = SavedSearchConfigEntry(**entry)
                saved_searches.append(SavedSearch(
                    name=saved_search_entry.name,
                    resource_name=saved_search_entry.resource_name,
                    query_id=saved_search_entry.query_id,
                    user_id=saved_search_entry.user_id,
                    create_time=saved_search_entry.create_time,
                    update_time=saved_search_entry.update_time,
                    description=saved_search_entry.description,
                    query=saved_search_entry.query,
                    sharing_mode=saved_search_entry.sharing_mode,
                    query_type=saved_search_entry.query_type,
                    placeholder_names=saved_search_entry.placeholder_names,
                    placeholder_descriptions=saved_search_entry.placeholder_descriptions,
                ))

        return cls(saved_searches)

    @classmethod
    def check_saved_search_config(cls, config: dict[str, Any]):
        """Check saved search config file for invalid keys."""
        valid_keys = {
            'name', 'resource_name', 'query_id', 'user_id', 'create_time',
            'update_time', 'description', 'query', 'sharing_mode', 'query_type',
            'placeholder_names', 'placeholder_descriptions'
        }

        for key in config.keys():
            if key not in valid_keys:
                LOGGER.warning("Invalid key '%s' found in saved search config", key)

    def dump_saved_search_config(self):
        """Dump the configuration and metadata for a collection of saved searches."""
        config = {'saved_searches': []}

        for saved_search in self.saved_searches:
            entry = SavedSearchConfigEntry(
                name=saved_search.name,
                resource_name=saved_search.resource_name,
                query_id=saved_search.query_id,
                user_id=saved_search.user_id,
                create_time=saved_search.create_time,
                update_time=saved_search.update_time,
                description=saved_search.description,
                query=saved_search.query,
                sharing_mode=saved_search.sharing_mode,
                query_type=saved_search.query_type,
                placeholder_names=saved_search.placeholder_names,
                placeholder_descriptions=saved_search.placeholder_descriptions,
            )
            config['saved_searches'].append(entry.model_dump(exclude_none=False))

        with open(SAVED_SEARCH_CONFIG_FILE, 'w', encoding='utf-8') as f:
            ruamel_yaml.dump(config, f)

    @classmethod
    def get_remote_saved_searches(cls, http_session: requests.AuthorizedSession
        ) -> 'SavedSearches':
        """Retrieve the latest version of all saved searches from Google SecOps."""
        response = list_saved_searches(http_session)

        saved_searches = []
        if 'saved_searches' in response:
            saved_searches = cls.parse_saved_searches(response['saved_searches'])

        return cls(saved_searches)

    @classmethod
    def update_remote_saved_searches(cls, http_session: requests.
        AuthorizedSession, saved_searches_config_file: pathlib.Path=
        SAVED_SEARCH_CONFIG_FILE) -> (dict[str, list[tuple[str, str]]] | None):
        """Update saved searches in Google SecOps based on a local config file."""
        # Load local config
        local_saved_searches = cls.load_saved_search_config(saved_search_config_file=saved_searches_config_file)

        # Get remote saved searches
        remote_saved_searches = cls.get_remote_saved_searches(http_session)

        # Create lookup dictionaries
        local_by_name = {ss.name: ss for ss in local_saved_searches.saved_searches}
        remote_by_name = {ss.name: ss for ss in remote_saved_searches.saved_searches}

        results: dict[str, list[tuple[str, str]]] = {
            'created': [],
            'updated': [],
            'unchanged': [],
        }

        # Check for new or updated saved searches
        for name, local_ss in local_by_name.items():
            if name not in remote_by_name:
                # Create new saved search
                try:
                    create_saved_search(http_session, local_ss)
                    results['created'].append((name, 'created'))
                    LOGGER.info("Created saved search: %s", name)
                except Exception as e:
                    LOGGER.error("Failed to create saved search %s: %s", name, e)
            else:
                remote_ss = remote_by_name[name]
                # Check if update is needed (compare query and description)
                if (local_ss.query != remote_ss.query or
                    local_ss.description != remote_ss.description or
                    local_ss.sharing_mode != remote_ss.sharing_mode):
                    try:
                        # Use the local search but preserve the resource_name from remote
                        update_ss = SavedSearch(
                            name=local_ss.name,
                            resource_name=remote_ss.resource_name,
                            query_id=local_ss.query_id,
                            user_id=local_ss.user_id,
                            create_time=local_ss.create_time,
                            update_time=local_ss.update_time,
                            description=local_ss.description,
                            query=local_ss.query,
                            sharing_mode=local_ss.sharing_mode,
                            query_type=local_ss.query_type,
                            placeholder_names=local_ss.placeholder_names,
                            placeholder_descriptions=local_ss.placeholder_descriptions,
                        )
                        update_saved_search(http_session, update_ss)
                        results['updated'].append((name, 'updated'))
                        LOGGER.info("Updated saved search: %s", name)
                    except Exception as e:
                        LOGGER.error("Failed to update saved search %s: %s", name, e)
                else:
                    results['unchanged'].append((name, 'unchanged'))
                    LOGGER.info("Saved search unchanged: %s", name)

        return results
