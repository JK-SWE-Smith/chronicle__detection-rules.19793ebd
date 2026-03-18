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
"""Create a new saved search.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.users.searchQueries/create
"""

import logging
import os
import time
from typing import Any

from google.auth.transport import requests

LOGGER = logging.getLogger()


def create_saved_search(http_session: requests.AuthorizedSession, name: str,
    query: str, description: (str | None)=None, sharing_mode: (str | None)=
    None, placeholder_names: (list[str] | None)=None,
    placeholder_descriptions: (list[str] | None)=None, max_retries: int=3
    ) ->dict[str, Any]:
    """Creates a new saved search.

  Args:
    http_session: Authorized session for HTTP requests.
    name: The unique display name for the new saved search.
    query: The query for the saved search. Reference -
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.users.searchQueries#SearchQuery
    description (optional): A user-provided description of the saved search.
    sharing_mode (optional): The sharing mode for the saved search. Reference -
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.users.searchQueries#SharingMode
    placeholder_names (optional): A list of names for the query placeholders to
      be shown in the UI. Each element's position corresponds to the
      description in the placeholder_descriptions field.
    placeholder_descriptions (optional): A list of descriptions for the query
      placeholders to be shown in the UI. Each element's position corresponds
      to the name in the placeholder_names field.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New saved search.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Build the request body
    request_body = {
        "name": name,
        "query": query,
    }
    
    # Add optional fields if provided
    if description is not None:
        request_body["description"] = description
    if sharing_mode is not None:
        request_body["sharingMode"] = sharing_mode
    if placeholder_names is not None:
        request_body["placeholderNames"] = placeholder_names
    if placeholder_descriptions is not None:
        request_body["placeholderDescriptions"] = placeholder_descriptions
    
    # Get the base URL from environment variable or construct it
    # The API uses projects/*/locations/*/instances/*/users/* as parent
    base_url = os.environ.get("CHRONICLE_API_URL", "https://chronicle.googleapis.com")
    project = os.environ.get("CHRONICLE_PROJECT", "")
    location = os.environ.get("CHRONICLE_LOCATION", "us")
    instance = os.environ.get("CHRONICLE_INSTANCE", "")
    user = os.environ.get("CHRONICLE_USER", "-")
    
    # Construct the parent resource path
    parent = f"projects/{project}/locations/{location}/instances/{instance}/users/{user}"
    url = f"{base_url}/v1alpha/{parent}/searchQueries"
    
    # Make the request with retry logic
    retry_count = 0
    backoff_time = 1  # Start with 1 second backoff
    
    while True:
        try:
            response = http_session.post(url, json=request_body)
            
            # Check for rate limiting (429) and retry
            if response.status_code == 429 and retry_count < max_retries:
                LOGGER.warning(
                    f"Rate limited (429), retrying in {backoff_time} seconds. "
                    f"Attempt {retry_count + 1}/{max_retries}"
                )
                time.sleep(backoff_time)
                backoff_time *= 2  # Exponential backoff
                retry_count += 1
                continue
            
            # For other errors or success, raise if not 2xx
            response.raise_for_status()
            return response.json()
            
        except requests.exceptions.HTTPError:
            # Re-raise HTTP errors (will be raised by raise_for_status above)
            raise
        except requests.exceptions.JSONDecodeError:
            # Re-raise JSON decode errors
            raise
