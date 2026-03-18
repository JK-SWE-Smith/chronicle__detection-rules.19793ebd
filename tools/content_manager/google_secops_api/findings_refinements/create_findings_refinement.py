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
"""Create a new findings refinement.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.findingsRefinements/create
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def create_findings_refinement(http_session: requests.AuthorizedSession,
    display_name: str, findings_refinement_type: str, query: str,
    max_retries: int=3) ->Mapping[str, Any]:
    """Creates a new findings refinement.

  Args:
    http_session: Authorized session for HTTP requests.
    display_name: Display name for the findings refinement
    findings_refinement_type: The type of findings refinement to create.
      Reference
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.findingsRefinements#FindingsRefinementType
    query: The query for the findings refinement. Works in conjunction with the
      type field to determine the findings refinement behavior. The syntax of
      this query is the same as a UDM search string.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New findings refinement. Reference:
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.findingsRefinements#FindingsRefinement

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Construct the parent resource from environment variables
    project_id = os.environ.get('CHRONICLE_PROJECT_ID') or os.environ.get('PROJECT_ID')
    location = os.environ.get('CHRONICLE_LOCATION') or os.environ.get('LOCATION', 'us')
    instance_id = os.environ.get('CHRONICLE_INSTANCE_ID') or os.environ.get('INSTANCE_ID')
    
    if not all([project_id, location, instance_id]):
        raise ValueError(
            "Missing required environment variables. Please set "
            "CHRONICLE_PROJECT_ID (or PROJECT_ID), "
            "CHRONICLE_LOCATION (or LOCATION), and "
            "CHRONICLE_INSTANCE_ID (or INSTANCE_ID)."
        )
    
    parent = f"projects/{project_id}/locations/{location}/instances/{instance_id}"
    url = f"https://chronicle.googleapis.com/v1alpha/{parent}/findingsRefinements"
    
    # Build the request payload
    payload = {
        "displayName": display_name,
        "type": findings_refinement_type,
        "query": query
    }
    
    # Make the HTTP POST request with retry logic
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.post(url, json=payload)
            response.raise_for_status()
            return response.json()
        except requests.exceptions.HTTPError as e:
            # Retry on 429 Too Many Requests
            if e.response.status_code == 429 and attempt < max_retries - 1:
                retry_after = int(e.response.headers.get('Retry-After', 60))
                LOGGER.warning(
                    f"Rate limited (429). Retrying after {retry_after} seconds. "
                    f"Attempt {attempt + 1}/{max_retries}"
                )
                time.sleep(retry_after)
                last_exception = e
            else:
                raise
        except requests.exceptions.JSONDecodeError as e:
            LOGGER.error(f"Failed to decode JSON response: {e}")
            raise
    
    # If we exhausted all retries, raise the last exception
    raise last_exception
