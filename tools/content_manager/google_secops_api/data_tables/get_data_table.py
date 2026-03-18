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
"""Retrieve a data table.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables/get
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def get_data_table(http_session: requests.AuthorizedSession, resource_name:
    str, max_retries: int=3) ->Mapping[str, Any]:
    """Retrieves a data table.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the data table to retrieve. Format:
      projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    The requested data table.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Base URL for Google Chronicle API
    base_url = "https://chronicle.googleapis.com/"
    
    # Construct the full URL
    # The resource_name format is: projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}
    url = f"{base_url}v1alpha/{resource_name}"
    
    retry_count = 0
    backoff_factor = 1  # Start with 1 second delay
    
    while retry_count <= max_retries:
        try:
            response = http_session.get(url)
            
            # Check for retryable status codes (429 Too Many Requests)
            if response.status_code == 429 and retry_count < max_retries:
                retry_count += 1
                sleep_time = backoff_factor * (2 ** (retry_count - 1))  # Exponential backoff
                LOGGER.warning(f"Received 429, retrying in {sleep_time} seconds (attempt {retry_count}/{max_retries})")
                time.sleep(sleep_time)
                continue
            
            # For other errors or successful responses, raise or return
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError:
            # Re-raise HTTP errors (non-retryable ones will propagate)
            raise
        except requests.exceptions.JSONDecodeError:
            # Re-raise JSON decode errors
            raise
    
    # If we've exhausted retries
    raise requests.exceptions.HTTPError(f"Failed after {max_retries} retries")
