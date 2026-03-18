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
"""Update an existing data table row.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables.dataTableRows/patch
"""

import logging
import os
import time
from typing import Any, List, Mapping

from google.auth.transport import requests


LOGGER = logging.getLogger()


def update_data_table_row(http_session: requests.AuthorizedSession,
    resource_name: str, updates: Mapping[str, Any], update_mask: (List[str] |
    None)=None, max_retries: int=3) ->Mapping[str, Any]:
    """Updates an existing data table row.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the data table row to update. Format:
      projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}/dataTableRows/{data_table_row}
    updates: A dictionary containing the updates to make to the data table
      Example - A value of {"values": ["user1", "desktop1"]} will update the
      column values for the data table row accordingly.
    update_mask (optional): The list of fields to update for the data table. If
      no update_mask is provided, all non-empty fields will be updated.
      Example - An update_mask of ["values"] will update the column values for
      the row in the data table.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    The updated data table row.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Build the URL from the resource name
    base_url = "https://chronicle.googleapis.com/v1alpha"
    url = f"{base_url}/{resource_name}"
    
    # Prepare the request body
    body = updates
    
    # Prepare query parameters
    params = {}
    if update_mask:
        params["updateMask"] = ",".join(update_mask)
    
    # Retry loop for handling rate limiting (429) and transient errors
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.patch(url, json=body, params=params)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            last_exception = e
            # Retry on rate limit (429) if we have retries left
            if e.response is not None and e.response.status_code == 429:
                if attempt < max_retries - 1:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    LOGGER.warning(
                        f"Rate limited (429), retrying in {wait_time} seconds "
                        f"(attempt {attempt + 1}/{max_retries})"
                    )
                    time.sleep(wait_time)
                    continue
            # For other HTTP errors, raise immediately
            raise
    
    # If we've exhausted all retries, raise the last exception
    raise last_exception
