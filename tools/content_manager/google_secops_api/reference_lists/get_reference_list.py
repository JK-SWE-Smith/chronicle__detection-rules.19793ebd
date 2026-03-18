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
"""Retrieve a reference list.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.referenceLists/get
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def get_reference_list(http_session: requests.AuthorizedSession,
    resource_name: str, view: (str | None)='REFERENCE_LIST_VIEW_FULL',
    max_retries: int=3) ->Mapping[str, Any]:
    """Retrieves a reference list.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the reference list to retrieve. Format:
      projects/{project}/locations/{location}/instances/{instance}/referenceLists/{reference_list_name}
      view (optional): The scope of fields to populate for the ReferenceList
      being returned. Reference:
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/ReferenceListView
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    Content and metadata about the requested reference list.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Construct the base URL for the Chronicle API
    base_url = "https://chronicle.googleapis.com"
    url = f"{base_url}/v1alpha/{resource_name}"
    
    # Prepare query parameters
    params = {}
    if view is not None:
        params['view'] = view
    
    # Retry loop for handling rate limiting (429) and other transient errors
    for attempt in range(max_retries):
        try:
            response = http_session.get(url, params=params)
            
            # Check for successful response
            if response.status_code == 200:
                return response.json()
            
            # Handle rate limiting (429) with retry
            if response.status_code == 429:
                # Use exponential backoff: 1s, 2s, 4s, etc.
                wait_time = 2 ** attempt
                LOGGER.warning(
                    f"Rate limited (429). Retrying in {wait_time} seconds. "
                    f"Attempt {attempt + 1}/{max_retries}"
                )
                time.sleep(wait_time)
                continue
            
            # For other error status codes, raise exception immediately
            response.raise_for_status()
            
        except requests.exceptions.RequestException:
            # Re-raise any request exceptions
            raise
    
    # If we've exhausted all retries, raise an exception
    response.raise_for_status()
