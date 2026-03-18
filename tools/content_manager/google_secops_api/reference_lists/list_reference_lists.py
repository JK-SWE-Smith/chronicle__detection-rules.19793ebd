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
"""Retrieve a list of reference lists.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.referenceLists/list
"""

import logging
import os
import time
from typing import Any, List, Mapping, Tuple

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_reference_lists(http_session: requests.AuthorizedSession,
    page_size: (int | None)=None, page_token: (str | None)=None, view: (str |
    None)='REFERENCE_LIST_VIEW_FULL', max_retries: int=3) ->Tuple[List[
    Mapping[str, Any]], str]:
    """Retrieve a list of reference lists.

  Args:
    http_session: Authorized session for HTTP requests.
    page_size (optional): Maximum number of reference lists to return. Must be
      non-negative, and is capped at a server-side limit of 1000. A
      server-side default of 100 is used if the size is 0 or a None value.
    page_token (optional): Page token from a previous ListReferenceLists call
      used for pagination. The first page is retrieved if the token is the
      empty string or a None value.
    view (optional): The scope of fields to populate for the ReferenceList
      being returned. Reference:
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/ReferenceListView
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    List of reference lists and a page token for the next page of reference
    lists, if there are any.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get project, location, and instance from environment variables
    project = os.environ.get('CHRONICLE_PROJECT')
    location = os.environ.get('CHRONICLE_LOCATION', 'us')
    instance = os.environ.get('CHRONICLE_INSTANCE')
    
    if not project or not instance:
        raise ValueError("CHRONICLE_PROJECT and CHRONICLE_INSTANCE environment variables must be set")
    
    # Construct the URL
    base_url = f"https://chronicle.googleapis.com/v1alpha/projects/{project}/locations/{location}/instances/{instance}/referenceLists"
    
    # Build query parameters
    params = {}
    if page_size is not None:
        params['pageSize'] = page_size
    if page_token is not None:
        params['pageToken'] = page_token
    if view is not None:
        params['view'] = view
    
    # Make the request with retry logic
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.get(base_url, params=params)
            
            # Check for retryable errors (429)
            if response.status_code == 429:
                if attempt < max_retries - 1:
                    # Exponential backoff
                    wait_time = 2 ** attempt
                    LOGGER.warning(f"Rate limited (429). Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
                else:
                    raise response.raise_for_status()
            
            # For other errors, raise immediately
            response.raise_for_status()
            
            # Parse the response
            data = response.json()
            
            # Extract reference lists and next page token
            reference_lists = data.get('referenceLists', [])
            next_page_token = data.get('nextPageToken', '')
            
            return reference_lists, next_page_token
            
        except requests.exceptions.HTTPError as e:
            last_exception = e
            if attempt < max_retries - 1:
                # For 429, retry with backoff; for other errors, don't retry
                if hasattr(e, 'response') and e.response.status_code == 429:
                    wait_time = 2 ** attempt
                    LOGGER.warning(f"HTTP error {e.response.status_code}. Retrying in {wait_time} seconds...")
                    time.sleep(wait_time)
                    continue
            raise
        except requests.exceptions.JSONDecodeError as e:
            raise
    
    # If we've exhausted all retries
    if last_exception:
        raise last_exception
