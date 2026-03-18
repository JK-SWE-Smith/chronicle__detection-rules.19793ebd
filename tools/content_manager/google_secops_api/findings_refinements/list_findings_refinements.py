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
"""Retrieve a list of findings refinements.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.findingsRefinements/list
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_findings_refinements(http_session: requests.AuthorizedSession,
    page_size: (int | None)=None, page_token: (str | None)=None,
    max_retries: int=3) ->tuple[list[Mapping[str, Any]], str]:
    """Retrieve a list of findings refinements.

  Args:
    http_session: Authorized session for HTTP requests.
    page_size (optional): Maximum number of findings refinements to return. A
      server-side default of 100 is used if the size is 0 or a None value.
    page_token (optional): Page token from a previous ListFindingsRefinements
      call used for pagination. The first page is retrieved if the token is the
      empty string or a None value.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    List of findings refinements and a page token for the next page of findings
    refinements, if there are any.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get parent resource from environment variables
    project = os.environ.get('CHRONICLE_PROJECT')
    location = os.environ.get('CHRONICLE_LOCATION', 'us')
    instance = os.environ.get('CHRONICLE_INSTANCE')
    
    if not project or not instance:
        raise ValueError(
            'CHRONICLE_PROJECT and CHRONICLE_INSTANCE environment variables '
            'must be set'
        )
    
    # Build the API URL
    parent = f'projects/{project}/locations/{location}/instances/{instance}'
    base_url = 'https://chronicle.googleapis.com/v1alpha'
    url = f'{base_url}/{parent}/findingsRefinements'
    
    # Prepare query parameters
    params = {}
    if page_size is not None:
        params['pageSize'] = page_size
    if page_token is not None:
        params['pageToken'] = page_token
    
    # Retry logic for transient errors
    retry_count = 0
    while True:
        try:
            response = http_session.get(url, params=params)
            response.raise_for_status()
            break
        except requests.exceptions.HTTPError as e:
            # Retry on 429 Too Many Requests
            if e.response.status_code == 429 and retry_count < max_retries:
                retry_count += 1
                # Extract retry delay from response headers if available
                retry_after = e.response.headers.get('Retry-After', '1')
                try:
                    delay = int(retry_after)
                except ValueError:
                    delay = 1
                LOGGER.warning(
                    f'Received 429, retrying (attempt {retry_count}/{max_retries}) '
                    f'after {delay} seconds'
                )
                time.sleep(delay)
            else:
                raise
    
    # Parse response
    data = response.json()
    findings_refinements = data.get('findingsRefinements', [])
    next_page_token = data.get('nextPageToken', '')
    
    return findings_refinements, next_page_token
