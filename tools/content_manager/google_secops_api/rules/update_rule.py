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
"""Update an existing rule.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.rules/patch
"""

import logging
import os
import time
from typing import Any, List, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def update_rule(http_session: requests.AuthorizedSession, resource_name:
    str, update_mask: List[str], updates: Mapping[str, Any], max_retries: int=3
    ) ->Mapping[str, Any]:
    """Updates an existing rule.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the rule to update. Format:
      projects/{project}/locations/{location}/instances/{instance}/rules/{rule_id}
    update_mask: The list of fields to update for the rule. Example: An
      update_mask of ["text"] will update the text field for a
      rule i.e. create a new version for the rule.
    updates: A dictionary containing the updates to make to the rule. Example:
      A value of {"text": "New YARA-L 2.0 rule"} will update the
      text field for the rule i.e. create a new version for the rule.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New version of the rule.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Build the update mask as a comma-separated string
    update_mask_str = ','.join(update_mask)
    
    retry_count = 0
    while True:
        response = http_session.patch(
            resource_name,
            params={'updateMask': update_mask_str},
            json=updates
        )
        
        # Retry on 429 (Too Many Requests) with exponential backoff
        if response.status_code == 429:
            if retry_count >= max_retries:
                response.raise_for_status()
            retry_count += 1
            # Exponential backoff: 1s, 2s, 4s, etc.
            sleep_time = 2 ** (retry_count - 1)
            LOGGER.warning(f"Received 429, retrying in {sleep_time} seconds (attempt {retry_count}/{max_retries})")
            time.sleep(sleep_time)
            continue
        
        # For all other status codes (including errors), raise exception if not 2xx
        response.raise_for_status()
        return response.json()
