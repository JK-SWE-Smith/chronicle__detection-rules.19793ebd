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
"""Retrieve a list of rules.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.rules/list
"""

import logging
import os
import time
from typing import Any, List, Mapping, Tuple

from google.auth.transport import requests

LOGGER = logging.getLogger()


def list_rules(http_session: requests.AuthorizedSession, page_size: (int |
    None)=None, page_token: (str | None)=None, view: (str | None)='FULL',
    max_retries: int=3) ->Tuple[List[Mapping[str, Any]], str]:
    """Retrieve a list of rules.

  Args:
    http_session: Authorized session for HTTP requests.
    page_size (optional): Maximum number of rules to return. Must be
      non-negative, and is capped at a server-side limit of 1000. A
      server-side default of 100 is used if the size is 0 or a None value.
    page_token (optional): Page token from a previous ListRules call used for
      pagination. The first page is retrieved if the token is the empty string
      or a None value.
    view (optional): The scope of fields to populate for the Rule being
      returned. Reference:
      https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/RuleView
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    List of rules and a page token for the next page of rules, if there are
    any.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    # Get configuration from environment variables
    project_id = os.environ.get("CHRONICLE_PROJECT_ID")
    location = os.environ.get("CHRONICLE_LOCATION", "us")
    instance = os.environ.get("CHRONICLE_INSTANCE")

    if not project_id or not instance:
        raise ValueError(
            "CHRONICLE_PROJECT_ID and CHRONICLE_INSTANCE environment "
            "variables must be set"
        )

    # Construct the API URL
    base_url = (
        f"https://chronicle.googleapis.com/v1alpha/projects/"
        f"{project_id}/locations/{location}/instances/{instance}/rules"
    )

    # Build query parameters
    params = {}
    if page_size is not None:
        params["pageSize"] = page_size
    if page_token is not None:
        params["pageToken"] = page_token
    if view is not None:
        params["view"] = view

    # Make the request with retry logic
    last_exception = None
    for attempt in range(max_retries):
        try:
            response = http_session.get(base_url, params=params)
            response.raise_for_status()
            break
        except requests.exceptions.HTTPError as e:
            last_exception = e
            # Retry on 429 Too Many Requests
            if e.response is not None and e.response.status_code == 429:
                if attempt < max_retries - 1:
                    # Extract retry delay from response headers if available
                    retry_after = e.response.headers.get("Retry-After", "1")
                    try:
                        delay = int(retry_after)
                    except ValueError:
                        delay = 1
                    LOGGER.warning(
                        f"Rate limited (429), retrying after {delay} seconds "
                        f"(attempt {attempt + 1}/{max_retries})"
                    )
                    time.sleep(delay)
                    continue
            # For other errors, raise immediately
            raise

    if last_exception is not None:
        raise last_exception

    # Parse the response
    result = response.json()

    # Extract rules and next page token
    rules = result.get("rules", [])
    next_page_token = result.get("nextPageToken", "")

    return rules, next_page_token
