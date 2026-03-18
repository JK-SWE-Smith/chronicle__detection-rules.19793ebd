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
"""Verify that a rule is a valid YARA-L 2.0 rule without creating a new rule or evaluating it over data.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances/verifyRuleText
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def verify_rule(http_session: requests.AuthorizedSession, rule_text: str,
    max_retries: int=3) -> Mapping[str, Any]:
    """Verifies that a rule is a valid YARA-L 2.0 rule without creating a new rule or evaluating it over data.

  Args:
    http_session: Authorized session for HTTP requests.
    rule_text: The content of the YARA-L 2.0 rule.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    Response message with results of whether rule was verified successfully.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get API endpoint from environment or use default
    api_endpoint = os.environ.get('CHRONICLE_API_ENDPOINT', 'https://chronicle.googleapis.com')
    
    # Construct the full URL for the verifyRuleText endpoint
    # The API uses v1alpha and the :verifyRuleText method
    url = f'{api_endpoint}/v1alpha/projects/-/locations/-/instances/-:verifyRuleText'
    
    # Prepare request body
    request_body = {
        'ruleText': rule_text
    }
    
    # Implement retry logic with exponential backoff
    retry_count = 0
    while True:
        try:
            response = http_session.post(url, json=request_body)
            
            # Check for retryable errors (429 Too Many Requests or 5xx Server Errors)
            if response.status_code == 429 or (response.status_code >= 500 and response.status_code < 600):
                if retry_count < max_retries:
                    retry_count += 1
                    # Exponential backoff: wait 2^retry_count seconds
                    wait_time = 2 ** retry_count
                    LOGGER.warning(f'Received status code {response.status_code}, retrying in {wait_time} seconds (attempt {retry_count}/{max_retries})')
                    time.sleep(wait_time)
                    continue
                else:
                    # Max retries reached, raise the error
                    response.raise_for_status()
            
            # For all other responses (including successful 2xx), raise if it's an error
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError:
            # Re-raise HTTP errors (non-retryable ones will propagate here)
            raise
