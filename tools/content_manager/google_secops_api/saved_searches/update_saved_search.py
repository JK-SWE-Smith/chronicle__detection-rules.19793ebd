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
"""Update an existing saved search.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.users.searchQueries/patch
"""

import logging
import os
import time
from typing import Any

from google.auth.transport import requests


LOGGER = logging.getLogger()


def update_saved_search(http_session: requests.AuthorizedSession,
    resource_name: str, updates: dict[str, Any], update_mask: (list[str] |
    None)=None, max_retries: int=3) ->dict[str, Any]:
    """Updates an existing saved search.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the saved search to update. Format:
      projects/{project}/locations/{location}/instances/{instance}/users/me/searchQueries/{saved_search_uuid}
    updates: A dictionary containing the updates to make to the saved search
      Example - A value of {"description": "My new saved search description"}
      will update the description for the saved search accordingly.
    update_mask (optional): The list of fields to update for the saved search.
      If no update_mask is provided, all non-empty fields will be updated.
      Example - An update_mask of ["description"] will update the description
      for the saved search.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New version of the saved search.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Construct the API URL from the resource name
    # The resource_name format is: projects/{project}/locations/{location}/instances/{instance}/users/me/searchQueries/{saved_search_uuid}
    base_url = os.environ.get('CHRONICLE_API_URL', 'https://chronicle.googleapis.com')
    url = f"{base_url}/v1alpha/{resource_name}"
    
    # Prepare query parameters
    params = {}
    if update_mask is not None:
        params['updateMask'] = ','.join(update_mask)
    elif updates:
        # If no update_mask provided, compute it from the keys of updates
        params['updateMask'] = ','.join(updates.keys())
    
    # Implement retry logic with exponential backoff
    for attempt in range(max_retries):
        try:
            response = http_session.patch(url, json=updates, params=params)
            
            # Handle rate limiting (HTTP 429) with retry
            if response.status_code == 429:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt  # Exponential backoff: 1, 2, 4, ...
                    LOGGER.warning(f"Rate limited (HTTP 429). Retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})...")
                    time.sleep(wait_time)
                    continue
                else:
                    response.raise_for_status()
            else:
                # For other status codes, raise exception if it's an error
                response.raise_for_status()
            
            return response.json()
            
        except requests.exceptions.RequestException as e:
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                LOGGER.warning(f"Request failed: {e}. Retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})...")
                time.sleep(wait_time)
            else:
                raise
