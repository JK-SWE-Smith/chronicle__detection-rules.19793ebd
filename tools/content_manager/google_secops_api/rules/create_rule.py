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
"""Create a new rule.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.rules/create
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def create_rule(http_session: requests.AuthorizedSession, rule_text: str,
    max_retries: int=3) ->Mapping[str, Any]:
    """Creates a new rule.

  Args:
    http_session: Authorized session for HTTP requests.
    rule_text: The content of the YARA-L 2.0 rule.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New rule.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get configuration from environment variables
    project = os.environ.get('CHRONICLE_PROJECT')
    location = os.environ.get('CHRONICLE_LOCATION', 'us')
    instance = os.environ.get('CHRONICLE_INSTANCE')
    
    if not project or not instance:
        raise ValueError(
            "CHRONICLE_PROJECT and CHRONICLE_INSTANCE environment variables "
            "must be set"
        )
    
    # Construct the parent resource path
    parent = f"projects/{project}/locations/{location}/instances/{instance}"
    url = f"https://chronicle.googleapis.com/v1alpha/{parent}/rules"
    
    # Prepare request body
    body = {
        "rule": rule_text
    }
    
    # Retryable status codes
    retryable_codes = {429, 500, 502, 503, 504}
    
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.post(url, json=body)
            
            # Check if we should retry
            if response.status_code in retryable_codes and attempt < max_retries - 1:
                wait_time = (2 ** attempt) + 1  # Exponential backoff: 2, 5, 11 seconds
                LOGGER.warning(
                    f"Received status code {response.status_code}, "
                    f"retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
                continue
            
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            last_exception = e
            # Check if error is retryable and we have retries left
            if e.response is not None and e.response.status_code in retryable_codes:
                if attempt < max_retries - 1:
                    wait_time = (2 ** attempt) + 1
                    LOGGER.warning(
                        f"HTTP error {e.response.status_code}, "
                        f"retrying in {wait_time} seconds (attempt {attempt + 1}/{max_retries})"
                    )
                    time.sleep(wait_time)
                    continue
            raise
    
    # If we get here, all retries failed
    if last_exception:
        raise last_exception
