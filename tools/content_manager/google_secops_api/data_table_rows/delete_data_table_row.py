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
"""Delete a data table row.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables.dataTableRows/delete
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def delete_data_table_row(http_session: requests.AuthorizedSession,
    resource_name: str, max_retries: int=3) -> Mapping[str, Any]:
    """Deletes a data table row.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the data table row to delete. Format:
      projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}/dataTableRows/{data_table_row}
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    An empty JSON object.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Base URL for Chronicle API
    base_url = "https://chronicle.googleapis.com"
    
    # Construct the full URL for the DELETE request
    url = f"{base_url}/v1alpha/{resource_name}"
    
    # Retry loop for handling rate limiting (429) and transient errors
    for attempt in range(max_retries):
        try:
            response = http_session.delete(url)
            
            # Check for rate limiting (429) and retry if attempts remain
            if response.status_code == 429:
                if attempt < max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s, etc.
                    sleep_time = 2 ** attempt
                    LOGGER.warning(
                        f"Rate limited (429). Retrying in {sleep_time} seconds. "
                        f"Attempt {attempt + 1} of {max_retries}"
                    )
                    time.sleep(sleep_time)
                    continue
                else:
                    # Max retries reached, raise the error
                    response.raise_for_status()
            
            # For all other responses (including other error codes), raise if needed
            response.raise_for_status()
            
            # Return empty JSON object on success
            if response.content:
                return response.json()
            return {}
            
        except requests.exceptions.HTTPError:
            # Re-raise HTTP errors
            raise
        except requests.exceptions.JSONDecodeError:
            # Re-raise JSON decode errors
            raise
