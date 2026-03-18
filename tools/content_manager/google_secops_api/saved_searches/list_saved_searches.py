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
"""Retrieve a list of saved searches for the current user.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.users.searchQueries/list
"""

import logging
import os
import time
from typing import Any

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_saved_searches(http_session: requests.AuthorizedSession, page_size:
    (int | None)=None, page_token: (str | None)=None, max_retries: int=3
    ) ->tuple[list[dict[str, Any]], str]:
    """Retrieve a list of saved searches for the current user.

  Args:
    http_session: Authorized session for HTTP requests.
    page_size (optional): Maximum number of saved searches to return. Must be
      non-negative, and is capped at a server-side limit of 1000. A
      server-side default of 100 is used if the size is 0 or a None value.
    page_token (optional): Page token from a previous call used for pagination.
      The first page is retrieved if the token is the empty string
      or a None value.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    List of saved searches and a page token for the next page of saved searches,
    if there are any.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get base URL from environment or use default Google Chronicle API URL
    base_url = os.environ.get('CHRONICLE_API_URL', 'https://chronicle.googleapis.com')
    
    # Get project, location, instance from environment variables
    project = os.environ.get('CHRONICLE_PROJECT', '')
    location = os.environ.get('CHRONICLE_LOCATION', 'us')
    instance = os.environ.get('CHRONICLE_INSTANCE', '')
    user = os.environ.get('CHRONICLE_USER', 'me')
    
    # Construct the API URL
    url = f"{base_url}/v1alpha/projects/{project}/locations/{location}/instances/{instance}/users/{user}/searchQueries:list"
    
    # Prepare query parameters
    params = {}
    if page_size is not None:
        params['pageSize'] = page_size
    if page_token is not None:
        params['pageToken'] = page_token
    
    # Implement retry logic with exponential backoff
    last_exception = None
    for attempt in range(max_retries + 1):
        try:
            response = http_session.get(url, params=params)
            
            # Retry on rate limiting (429) or server errors (5xx)
            if response.status_code == 429 or response.status_code >= 500:
                wait_time = 2 ** attempt
                LOGGER.warning(
                    f"Received status code {response.status_code}, "
                    f"retrying in {wait_time} seconds..."
                )
                time.sleep(wait_time)
                continue
                
            response.raise_for_status()
            break
            
        except requests.exceptions.RequestException as e:
            last_exception = e
            if attempt < max_retries:
                wait_time = 2 ** attempt
                LOGGER.warning(f"Request failed: {e}, retrying in {wait_time} seconds...")
                time.sleep(wait_time)
            else:
                raise
    
    if last_exception and response.status_code >= 400:
        raise last_exception
    
    # Parse the response
    data = response.json()
    saved_searches = data.get('savedSearches', [])
    next_page_token = data.get('nextPageToken', '')
    
    return saved_searches, next_page_token
