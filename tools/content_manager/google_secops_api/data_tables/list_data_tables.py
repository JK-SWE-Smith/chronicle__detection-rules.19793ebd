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
"""Retrieve a list of data tables.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables/list
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_data_tables(http_session: requests.AuthorizedSession, page_size: (
    int | None)=None, page_token: (str | None)=None, order_by: (str | None)
    =None, max_retries: int=3) ->tuple[list[Mapping[str, Any]], str]:
    """Retrieve a list of data tables.

  Args:
    http_session: Authorized session for HTTP requests.
    page_size (optional): Maximum number of data tables to return. Must be
      non-negative, and is capped at a server-side limit of 1000. A server-side
      default of 100 is used if the size is 0 or a None value.
    page_token (optional): Page token from a previous ListDataTables call used
      for pagination.
    order_by (optional): Configures the ordering of the DataTables in the
      response. Ordering by "create_time asc" is only supported at this time.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests).

  Returns:
    List of data tables and a page token for the next page of data tables, if
    there are any.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get base URL from environment variable or use default Google Chronicle API
    base_url = os.environ.get('CHRONICLE_API_URL', 'https://chronicle.googleapis.com')
    
    # Construct the full URL for listing data tables
    # The API reference shows: projects/{project}/locations/{location}/instances/{instance}/dataTables
    project = os.environ.get('CHRONICLE_PROJECT')
    location = os.environ.get('CHRONICLE_LOCATION', 'us')
    instance = os.environ.get('CHRONICLE_INSTANCE')
    
    if not project or not instance:
        raise ValueError("Missing required environment variables: CHRONICLE_PROJECT, CHRONICLE_INSTANCE")
    
    url = f"{base_url}/v1alpha/projects/{project}/locations/{location}/instances/{instance}/dataTables"
    
    # Prepare query parameters
    params = {}
    if page_size is not None:
        params['pageSize'] = page_size
    if page_token is not None:
        params['pageToken'] = page_token
    if order_by is not None:
        params['orderBy'] = order_by
    
    # Make the request with retry logic for rate limiting
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.get(url, params=params)
            
            # Handle rate limiting (429) with retry
            if response.status_code == 429:
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) + 1  # Exponential backoff: 2, 4, 8, ...
                    LOGGER.warning(f"Rate limited (429), retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
                else:
                    response.raise_for_status()
            
            # For other error status codes, raise immediately
            response.raise_for_status()
            
            # Parse the JSON response
            data = response.json()
            
            # Extract data tables and next page token
            data_tables = data.get('dataTables', [])
            next_page_token = data.get('nextPageToken', '')
            
            return data_tables, next_page_token
            
        except requests.exceptions.HTTPError:
            raise
        except requests.exceptions.JSONDecodeError:
            raise
        except Exception as e:
            last_exception = e
            if attempt < max_retries - 1:
                wait_time = (2 ** attempt) + 1
                LOGGER.warning(f"Request failed: {e}, retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
                continue
            else:
                raise
    
    # If we get here, all retries failed
    if last_exception:
        raise last_exception
    
    return [], ''
