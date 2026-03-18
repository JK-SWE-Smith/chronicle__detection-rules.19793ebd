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
"""Create a new data table.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables/create
"""

import logging
import os
import time
from typing import Any, Mapping, Sequence

from google.auth.transport import requests

LOGGER = logging.getLogger()


def create_data_table(http_session: requests.AuthorizedSession, name: str,
    description: str, column_info: Sequence[Mapping[str, Any]],
    row_time_to_live: (str | None)=None, max_retries: int=3) ->Mapping[str, Any
    ]:
    """Creates a new data table.

  Args:
    http_session: Authorized session for HTTP requests.
    name: The unique ID to use for the new data table. This is also the
      display name for the data table. It must satisfy the following
      requirements - Starts with a letter. - Contains only letters, numbers
      and underscore characters. - Must be unique and has length < 256.
    description: A user-provided description of the data table.
    column_info: Details of the columns for the data table. Reference -
      https://cloud.google.com/chronicle/docs/reference/rest/Shared.Types/BulkDataTableAsync#DataTableColumnInfo
    row_time_to_live (optional): Time to Live (TTL) for rows in the data
      table. (e.g. 24h, 48h, 3d). A row is deleted when its expiration time is
      reached. Minimum allowed value: 24h, Maximum allowed value: 365d.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New data table.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get the base URL from environment variable or use default
    base_url = os.environ.get("CHRONICLE_API_BASE_URL", "https://chronicle.googleapis.com")
    
    # Construct the parent resource path from environment variables
    project = os.environ.get("CHRONICLE_PROJECT", "")
    location = os.environ.get("CHRONICLE_LOCATION", "us")
    instance = os.environ.get("CHRONICLE_INSTANCE", "")
    
    # Build the full URL for the create data table API
    parent = f"projects/{project}/locations/{location}/instances/{instance}"
    url = f"{base_url}/v1alpha/{parent}/dataTables"
    
    # Build the request body
    request_body = {
        "name": name,
        "description": description,
        "columnInfo": list(column_info),
    }
    
    # Add optional row_time_to_live if provided
    if row_time_to_live is not None:
        request_body["rowTimeToLive"] = row_time_to_live
    
    # Make the HTTP POST request with retry logic
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.post(url, json=request_body)
            
            # Check for rate limiting (429) and retry
            if response.status_code == 429:
                LOGGER.warning(f"Rate limited (429), attempt {attempt + 1} of {max_retries}")
                if attempt < max_retries - 1:
                    # Exponential backoff: wait 2^attempt seconds
                    wait_time = 2 ** attempt
                    time.sleep(wait_time)
                    continue
                else:
                    # If we've exhausted retries, raise the error
                    response.raise_for_status()
            
            # For other errors, raise immediately
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            last_exception = e
            # Only retry on 429
            if response.status_code != 429:
                raise
    
    # If we get here, we exhausted retries on 429
    raise last_exception
