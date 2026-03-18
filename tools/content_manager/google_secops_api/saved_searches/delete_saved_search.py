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
"""Delete a saved search.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.users.searchQueries/delete
"""

import os
import time
from typing import Any

from google.auth.transport import requests


def delete_saved_search(http_session: requests.AuthorizedSession,
    resource_name: str, max_retries: int=3) -> dict[str, Any]:
    """Deletes a saved search.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the saved search to delete. Format:
      projects/{project}/locations/{location}/instances/{instance}/users/me/searchQueries/{saved_search_id}
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    An empty JSON object.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
  """
    base_url = "https://chronicle.googleapis.com/v1alpha/"
    url = f"{base_url}{resource_name}"
    
    for attempt in range(max_retries):
        response = http_session.delete(url)
        
        if response.status_code == 429:
            # Too Many Requests - retry with exponential backoff
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                time.sleep(wait_time)
                continue
            else:
                response.raise_for_status()
        elif response.status_code >= 500:
            # Server error - retry with exponential backoff
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                time.sleep(wait_time)
                continue
            else:
                response.raise_for_status()
        elif response.status_code >= 400:
            # Client error - don't retry, raise immediately
            response.raise_for_status()
        
        # Success (2xx) - return empty JSON object
        return {}
    
    # If we've exhausted retries, raise the last HTTP error
    response.raise_for_status()
    return {}
