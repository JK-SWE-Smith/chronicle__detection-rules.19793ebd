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
"""Retrieve a list of findings refinement deployment states.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances/listAllFindingsRefinementDeployments
"""

import logging
import os
import time
from typing import Any, List, Mapping, Tuple

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_findings_refinement_deployments(http_session: requests.
    AuthorizedSession, page_size: (int | None)=None, page_token: (str |
    None)=None, max_retries: int=3) ->Tuple[List[Mapping[str, Any]], str]:
    """Retrieve a list of findings refinement deployment states.

  Args:
    http_session: Authorized session for HTTP requests.
    page_size (optional): Maximum number of findings refinement deployments to
      return. A server-side default of 100 is used if the size is 0 or a None
      value. The maximum value is 1,000.
    page_token (optional): Page token from a previous
      ListAllFindingsRefinementDeployments call used for pagination. The first
      page is retrieved if the token is the empty string or a None value.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    List of findings refinement deployments and a page token for the next page
    of findings refinement deployments, if there are any.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get configuration from environment variables
    project = os.environ.get('CHRONICLE_PROJECT', 'projects/chronicledata')
    location = os.environ.get('CHRONICLE_LOCATION', 'us')
    instance = os.environ.get('CHRONICLE_INSTANCE', 'default')
    
    # Construct the API endpoint URL
    base_url = f"https://chronicle.googleapis.com/v1alpha/{project}/locations/{location}/instances/{instance}"
    url = f"{base_url}/findingsRefinementDeployments:listAll"
    
    # Prepare request payload
    payload = {}
    if page_size is not None:
        payload['pageSize'] = page_size
    if page_token is not None and page_token != '':
        payload['pageToken'] = page_token
    
    # Make the request with retry logic
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.post(url, json=payload)
            
            # Retry on rate limit (429) or server errors (5xx)
            if response.status_code == 429 or response.status_code >= 500:
                if attempt < max_retries - 1:
                    # Exponential backoff: 1s, 2s, 4s, etc.
                    wait_time = 2 ** attempt
                    LOGGER.warning(f"Received status {response.status_code}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                    time.sleep(wait_time)
                    continue
            
            # For other errors, raise immediately
            response.raise_for_status()
            
            # Parse response
            data = response.json()
            
            # Extract deployments and next page token
            deployments = data.get('findingsRefinementDeployments', [])
            next_page_token = data.get('nextPageToken', '')
            
            return deployments, next_page_token
            
        except requests.exceptions.HTTPError as e:
            last_exception = e
            # Don't retry on client errors (4xx except 429)
            if e.response is not None and 400 <= e.response.status_code < 500 and e.response.status_code != 429:
                raise
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                LOGGER.warning(f"HTTP error: {e}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
                continue
            raise
        except requests.exceptions.JSONDecodeError as e:
            last_exception = e
            if attempt < max_retries - 1:
                wait_time = 2 ** attempt
                LOGGER.warning(f"JSON decode error: {e}, retrying in {wait_time}s (attempt {attempt + 1}/{max_retries})")
                time.sleep(wait_time)
                continue
            raise
    
    # If we've exhausted all retries, raise the last exception
    if last_exception:
        raise last_exception
    
    return [], ''
