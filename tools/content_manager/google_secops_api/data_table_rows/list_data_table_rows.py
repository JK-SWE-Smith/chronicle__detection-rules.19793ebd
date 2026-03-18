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
"""List the rows of a data table.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables.dataTableRows/list
"""

import logging
import os
import time
from typing import Any, List, Mapping, Tuple

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_data_table_rows(http_session: requests.AuthorizedSession,
    resource_name: str, page_size: (int | None)=None, page_token: (str |
    None)=None, order_by: (str | None)=None, max_retries: int=3) ->Tuple[
    List[Mapping[str, Any]], str]:
    """List the rows of a data table.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the data table to list the rows for.
      Format -
      projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}
    page_size (optional): Maximum number of data table rows to return. Must be
      non-negative, and is capped at a server-side limit of 1000. A server-side
      default of 100 is used if the size is 0 or a None value.
    page_token (optional): Page token from a previous ListDataTableRows call
      used for pagination.
    order_by (optional): Configures the ordering of the DataTableRows in the
      response. Ordering by "create_time asc" is only supported at this time.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests).

  Returns:
    List of data table rows and a page token for the next page of data table
    rows, if there are any.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Base URL for Chronicle API
    base_url = "https://chronicle.googleapis.com"
    
    # Construct the full URL for the API endpoint
    url = f"{base_url}/v1alpha/{resource_name}/dataTableRows"
    
    # Build query parameters
    params = {}
    if page_size is not None:
        params['pageSize'] = page_size
    if page_token is not None:
        params['pageToken'] = page_token
    if order_by is not None:
        params['orderBy'] = order_by
    
    # Make the HTTP request with retry logic for 429 errors
    for attempt in range(max_retries):
        response = http_session.get(url, params=params)
        
        if response.status_code == 429:
            # Too Many Requests - retry with exponential backoff
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                LOGGER.debug(
                    f"Received 429 response, retrying in {wait_time} seconds "
                    f"(attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
                continue
            else:
                # Max retries reached
                response.raise_for_status()
        elif response.status_code >= 400:
            # Other HTTP errors - raise immediately
            response.raise_for_status()
        
        # Success - break out of retry loop
        break
    
    # Parse the JSON response
    response_data = response.json()
    
    # Extract data table rows and next page token from response
    rows = response_data.get('dataTableRows', [])
    next_page_token = response_data.get('nextPageToken', '')
    
    return rows, next_page_token
