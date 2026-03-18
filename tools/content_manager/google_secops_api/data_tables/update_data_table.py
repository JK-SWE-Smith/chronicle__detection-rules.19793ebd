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
"""Update an existing data table.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables/patch
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests


LOGGER = logging.getLogger()


def update_data_table(http_session: requests.AuthorizedSession,
    resource_name: str, updates: Mapping[str, Any], update_mask: (list[str] |
    None)=None, max_retries: int=3) -> Mapping[str, Any]:
    """Updates an existing data table.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the data table to update. Format:
      projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}
    updates: A dictionary containing the updates to make to the data table
      Example - A value of {"description": "My new data table description"} will
      update the description for the data table accordingly.
    update_mask (optional): The list of fields to update for the data table. If
      no update_mask is provided, all non-empty fields will be updated.
      Example - An update_mask of ["description"] will update the description
      for the data table.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New version of the data table.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Build the API URL using the resource name
    base_url = "https://chronicle.googleapis.com/v1alpha"
    url = f"{base_url}/{resource_name}"
    
    # Prepare the request body
    body = dict(updates)
    
    # Add updateMask if provided
    params = {}
    if update_mask:
        params["updateMask"] = ",".join(update_mask)
    
    # Make the request with retry logic
    for attempt in range(max_retries):
        response = http_session.patch(url, json=body, params=params)
        
        if response.status_code == 429:
            # Too Many Requests - retry with exponential backoff
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                LOGGER.warning(
                    f"Received 429 (Too Many Requests). Retrying in {wait_time} "
                    f"seconds (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
                continue
        elif response.status_code >= 400:
            # Other HTTP errors - raise exception
            response.raise_for_status()
        
        return response.json()
    
    # If we exhausted all retries, raise an error
    raise requests.exceptions.HTTPError(
        f"Failed to update data table after {max_retries} attempts"
    )
