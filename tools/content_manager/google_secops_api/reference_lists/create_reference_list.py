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
"""Create a new reference list.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.referenceLists/create
"""

import logging
import os
import time
from typing import Any, Mapping, Sequence

from google.auth.transport import requests

LOGGER = logging.getLogger()


def create_reference_list(http_session: requests.AuthorizedSession, name:
    str, description: str, entries: Sequence[str | None], syntax_type: (str |
    None)=None, max_retries: int=3) ->Mapping[str, Any]:
    """Creates a new reference list.

  Args:
    http_session: Authorized session for HTTP requests.
    name: The name for the new reference list.
    description: A user-provided description of the reference list.
    entries: A list of entries for the reference list.
    syntax_type: The syntax type indicating how list entries should be
      validated. Reference:
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.referenceLists#ReferenceListSyntaxType
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    New reference list.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Filter out None values from entries
    filtered_entries = [entry for entry in entries if entry is not None]
    
    # Build the request body
    body = {
        "name": name,
        "description": description,
        "entries": filtered_entries,
    }
    
    # Add syntax_type if provided
    if syntax_type is not None:
        body["syntaxType"] = syntax_type
    
    # Extract the parent resource from the name
    # name format: projects/{project}/locations/{location}/instances/{instance}/referenceLists/{list_name}
    # We need to remove the last segment (referenceLists/{list_name}) to get the parent
    parent_name = "/".join(name.split("/")[:-2])
    
    # Construct the URL
    url = f"https://chronicle.googleapis.com/v1alpha/{parent_name}/referenceLists"
    
    # Make the request with retry logic
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.post(url, json=body)
            
            # Handle rate limiting (429 Too Many Requests)
            if response.status_code == 429:
                wait_time = 2 ** attempt
                LOGGER.warning(
                    f"Rate limited (429), waiting {wait_time} seconds before "
                    f"retry (attempt {attempt + 1}/{max_retries})"
                )
                time.sleep(wait_time)
                continue
            
            # Raise HTTPError for other error status codes
            response.raise_for_status()
            
            # Return the parsed JSON response
            return response.json()
            
        except requests.exceptions.HTTPError as e:
            last_exception = e
            # Only retry on 429
            if e.response.status_code != 429:
                raise
    
    # If we exhausted all retries, raise the last exception
    if last_exception:
        raise last_exception
    
    # This should not happen, but raise a generic error if something goes wrong
    raise requests.exceptions.HTTPError("Failed to create reference list after retries")
