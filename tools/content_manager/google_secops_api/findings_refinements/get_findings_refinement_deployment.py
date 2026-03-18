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
"""Retrieve the deployment state for a findings refinement.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.findingsRefinements/getDeployment
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def get_findings_refinement_deployment(http_session: requests.
    AuthorizedSession, resource_name: str, max_retries: int=3) ->Mapping[
    str, Any]:
    """Retrieve the deployment state for a findings refinement.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the findings refinement deployment to
      retrieve. Format:
      projects/{project}/locations/{location}/instances/{instance}/findingsRefinements/{findings_refinement_id}
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    The finding refinement's deployment state. Reference:
    https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.findingsRefinements/getDeployment

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Build the URL for the getDeployment method
    # The resource_name is the full resource path, and we append /getDeployment
    url = f"{resource_name}/getDeployment"
    
    retry_count = 0
    backoff_factor = 1  # Start with 1 second delay
    
    while True:
        response = http_session.get(url)
        
        # Check for success
        if response.status_code < 400:
            return response.json()
        
        # Check if we should retry
        # Retry on 429 (Too Many Requests) and 5xx server errors
        if response.status_code == 429 or response.status_code >= 500:
            if retry_count < max_retries:
                retry_count += 1
                sleep_time = backoff_factor * (2 ** (retry_count - 1))  # Exponential backoff
                LOGGER.warning(
                    f"Received status code {response.status_code}, "
                    f"retrying (attempt {retry_count}/{max_retries}) after {sleep_time}s"
                )
                time.sleep(sleep_time)
                continue
            # If we've exhausted retries, fall through to raise the error
        
        # For all other errors (4xx except 429, or exhausted retries), raise HTTPError
        response.raise_for_status()
        
        # This line should never be reached, but just in case
        return response.json()
