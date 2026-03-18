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
"""Create a data table row.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables.dataTableRows/create
"""

import logging
import os
import time
from typing import Any, Mapping, Sequence

from google.auth.transport import requests

LOGGER = logging.getLogger()


def create_data_table_row(http_session: requests.AuthorizedSession,
    resource_name: str, row_values: Sequence[str], max_retries: int=3
    ) -> Mapping[str, Any]:
    """Create a data table row.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the data table to create a row for.
      Format -
      projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}
    row_values: The values for the row. These values should be in the same order
      as data table's columns.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New data table row.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Construct the URL for creating a data table row
    url = f"{resource_name}/dataTableRows"
    
    # Prepare the request body with row values
    body = {"values": list(row_values)}
    
    # Retry logic for handling rate limiting and transient errors
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.post(url, json=body)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            # Check if we should retry (e.g., 429 Too Many Requests)
            if e.response.status_code == 429 and attempt < max_retries - 1:
                # Exponential backoff: wait 2^attempt seconds
                wait_time = 2 ** attempt
                LOGGER.warning(
                    f"Received status code {e.response.status_code}. "
                    f"Retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
                last_exception = e
            else:
                # Re-raise the exception for non-retryable errors or when max retries exceeded
                raise
    
    # If we exhausted all retries, raise the last exception
    if last_exception:
        raise last_exception
