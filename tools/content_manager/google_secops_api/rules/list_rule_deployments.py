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
"""Retrieve a list of rule deployment states.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.rules.deployments/list
"""

import logging
import os
import time
from typing import Any, List, Mapping, Tuple

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_rule_deployments(http_session: requests.AuthorizedSession,
    page_size: (int | None)=None, page_token: (str | None)=None,
    max_retries: int=3) ->Tuple[List[Mapping[str, Any]], str]:
    """Retrieve a list of rule deployment states.

  Args:
    http_session: Authorized session for HTTP requests.
    page_size (optional): Maximum number of rule deployment states to return.
      Must be non-negative, and is capped at a server-side limit of 1000. A
      server-side default of 100 is used if the size is 0 or a None value.
    page_token (optional): Page token from a previous ListRuleDeployments call
      used for pagination. The first page is retrieved if the token is the
      empty string or a None value.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    List of rule deployments and a page token for the next page of rule
      deployments, if there are any. Reference:
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/RuleDeployment

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get configuration from environment variables
    project_id = os.environ.get('GOOGLE_CLOUD_PROJECT') or os.environ.get('PROJECT_ID')
    location = os.environ.get('CHRONICLE_LOCATION', 'us')
    instance = os.environ.get('CHRONICLE_INSTANCE')

    if not project_id:
        raise ValueError('Missing required environment variable: GOOGLE_CLOUD_PROJECT or PROJECT_ID')
    if not instance:
        raise ValueError('Missing required environment variable: CHRONICLE_INSTANCE')

    # Build the API endpoint URL
    base_url = f'https://chronicle.googleapis.com/v1alpha/projects/{project_id}/locations/{location}/instances/{instance}/rules/deployments:list'

    # Prepare request parameters
    params = {}
    if page_size is not None:
        params['pageSize'] = page_size
    if page_token:
        params['pageToken'] = page_token

    # Make HTTP request with retry logic for rate limiting (429)
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.get(base_url, params=params)
            
            # Handle rate limiting with retry
            if response.status_code == 429:
                if attempt < max_retries - 1:
                    wait_time = 2 ** attempt
                    LOGGER.warning(f'Rate limited (429), retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})')
                    time.sleep(wait_time)
                    continue
                else:
                    response.raise_for_status()
            
            response.raise_for_status()
            break
        except requests.exceptions.HTTPError as e:
            last_exception = e
            if attempt < max_retries - 1 and e.response.status_code == 429:
                wait_time = 2 ** attempt
                LOGGER.warning(f'HTTP error 429, retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})')
                time.sleep(wait_time)
                continue
            raise

    # Parse the response
    data = response.json()
    
    # Extract rule deployments and next page token
    deployments = data.get('ruleDeployments', [])
    next_page_token = data.get('nextPageToken', '')

    return deployments, next_page_token
