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
"""Create a new data table and populate its rows using the contents of a file.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables/upload
"""

import json
import logging
import os
import pathlib
import time
from typing import Any, Mapping, Sequence

from google.auth.transport import requests

LOGGER = logging.getLogger()


def upload_data_table(http_session: requests.AuthorizedSession, name: str,
    description: str, column_info: Sequence[Mapping[str, Any]], file_path:
    pathlib.Path, row_time_to_live: (str | None)=None, max_retries: int=3
    ) ->Mapping[str, Any]:
    """Creates a new data table and populates its rows using the contents of a file.

  Args:
    http_session: Authorized session for HTTP requests.
    name: The unique ID to use for the new data table. This is also the display
      name for the data table. It must satisfy the following requirements -
      Starts with a letter. - Contains only letters, numbers and underscore
      characters. - Must be unique and has length < 256.
    description: A user-provided description of the data table.
    column_info: Details of the columns for the data table. reference -
      https://cloud.google.com/chronicle/docs/reference/rest/Shared.Types/BulkDataTableAsync#DataTableColumnInfo
    file_path: The path to the file that will be used to populate the rows of
      the data table.
    row_time_to_live (optional): Time to Live (TTL) for rows in the data table.
      (e.g. 24h, 48h, 3d). A row is deleted when its expiration time is reached.
      Minimum allowed value: 24h, Maximum allowed value: 365d.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    An Operation that can be monitored for completion. Reference -
      https://cloud.google.com/chronicle/docs/reference/rest/Shared.Types/ListOperationsResponse#Operation

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Build the request body
    request_body = {
        "name": name,
        "description": description,
        "column_info": list(column_info),
    }
    
    # Add row_time_to_live if provided
    if row_time_to_live is not None:
        request_body["row_time_to_live"] = row_time_to_live
    
    # Read the file content
    file_content = file_path.read_bytes()
    filename = file_path.name
    
    # Prepare multipart request
    # The API expects a multipart upload with the JSON metadata and the file
    files = {
        "metadata": ("metadata.json", json.dumps(request_body), "application/json"),
        "file": (filename, file_content, "application/octet-stream"),
    }
    
    # Determine the upload URL
    # The name parameter may contain the full resource path or just the table ID
    # If it contains the full path, extract the parent; otherwise assume it's part of
    # a standard resource path or use a relative path
    # Based on the API pattern: projects/*/locations/*/instances/*/dataTables:upload
    parent_path = name if "/" in name else f"projects/-/locations/-/instances/-/dataTables/{name}"
    
    # Construct the upload endpoint URL
    # The API uses projects.locations.instances.dataTables:upload
    base_url = "https://chronicle.googleapis.com"
    upload_url = f"{base_url}/v1alpha/{parent_path}:upload"
    
    # Retry logic for handling rate limiting and transient errors
    retry_count = 0
    last_exception = None
    
    while retry_count <= max_retries:
        try:
            # Make the POST request
            response = http_session.post(
                upload_url,
                files=files,
            )
            
            # Check for rate limit (429) or server errors (5xx) to retry
            if response.status_code == 429 or (500 <= response.status_code < 600):
                retry_count += 1
                if retry_count <= max_retries:
                    # Exponential backoff
                    wait_time = 2 ** retry_count
                    LOGGER.warning(
                        f"Request received status {response.status_code}. "
                        f"Retrying in {wait_time} seconds (attempt {retry_count}/{max_retries})"
                    )
                    time.sleep(wait_time)
                    continue
                else:
                    break
            
            # For other errors, raise immediately
            response.raise_for_status()
            
            # Parse and return the JSON response
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            last_exception = e
            # Check if it's a retryable error
            if e.response is not None:
                if e.response.status_code == 429 or (500 <= e.response.status_code < 600):
                    retry_count += 1
                    if retry_count <= max_retries:
                        wait_time = 2 ** retry_count
                        LOGGER.warning(
                            f"Request received HTTP error {e.response.status_code}. "
                            f"Retrying in {wait_time} seconds (attempt {retry_count}/{max_retries})"
                        )
                        time.sleep(wait_time)
                        continue
            # Non-retryable error, raise immediately
            raise
        except requests.exceptions.JSONDecodeError as e:
            # If we got a successful response but it's not valid JSON,
            # this is an error condition
            last_exception = e
            raise
    
    # If we've exhausted retries, raise the last exception
    if last_exception:
        raise last_exception
    
    # This should not be reached, but return empty dict as fallback
    return {}
