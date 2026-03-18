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
"""Delete a data table.

API reference:
https://cloud.google.com/chronicle/docs/reference/rest/v1alpha/projects.locations.instances.dataTables/delete
"""

import logging
import os
import time
from typing import Any, Mapping

from google.auth.transport import requests

LOGGER = logging.getLogger()


def delete_data_table(http_session: requests.AuthorizedSession,
    resource_name: str, force: (bool | None)=False, max_retries: int=3
    ) ->Mapping[str, Any]:
    """Delete a data table.

  Args:
    http_session: Authorized session for HTTP requests.
    resource_name: The resource name of the data table to delete. Format:
      projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_id}
    force (optional): If set to True, the data table will be deleted as well as
      all of its rows. If set to False and the data table contains one or more
      rows, the request will fail.
    max_retries (optional): Maximum number of times to retry HTTP request if
      certain response codes are returned. For example: HTTP response status
      code 429 (Too Many Requests)

  Returns:
    An empty JSON object.

  Raises:
    requests.exceptions.HTTPError: HTTP request resulted in an error
    (response.status_code >= 400).
    requests.exceptions.JSONDecodeError: If the server response is not valid
    JSON.
  """
    base_url = "https://chronicle.googleapis.com/"
    url = f"{base_url}v1alpha/{resource_name}"
    
    params = {}
    if force is not None:
        params["force"] = str(force).lower()
    
    retry_count = 0
    while True:
        response = http_session.delete(url, params=params)
        
        if response.status_code == 429 and retry_count < max_retries:
            retry_count += 1
            wait_time = 2 ** retry_count
            LOGGER.warning(f"Received 429 Too Many Requests. Retrying in {wait_time} seconds (attempt {retry_count}/{max_retries})")
            time.sleep(wait_time)
            continue
        
        response.raise_for_status()
        return response.json()
