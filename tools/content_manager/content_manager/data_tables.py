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
"""Manage data tables in Google SecOps."""

import csv
import json
import logging
import pathlib
from typing import Any, Literal, Mapping, Sequence

from content_manager.common.custom_exceptions import DataTableConfigError
from google.auth.transport import requests
from google_secops_api.data_table_rows.bulk_create_data_table_rows import bulk_create_data_table_rows
from google_secops_api.data_table_rows.bulk_replace_data_table_rows import bulk_replace_data_table_rows
from google_secops_api.data_table_rows.list_data_table_rows import list_data_table_rows
from google_secops_api.data_tables.list_data_tables import list_data_tables
from google_secops_api.data_tables.update_data_table import update_data_table
from google_secops_api.data_tables.upload_data_table import upload_data_table
import pydantic
import ruamel.yaml
import yaml

LOGGER = logging.getLogger()

ROOT_DIR = pathlib.Path(__file__).parent.parent
DATA_TABLES_DIR = ROOT_DIR / "data_tables"
DATA_TABLE_CONFIG_FILE = ROOT_DIR / "data_table_config.yaml"
DATA_TABLE_COLUMN_TYPES = Literal["CIDR", "STRING", "REGEX"]  # pylint: disable="invalid-name"

# Use ruamel.yaml to raise an exception if a YAML file contains duplicate keys
# (i.e. duplicate data table names)
ruamel_yaml = ruamel.yaml.YAML(typ="safe")


class DataTableColumn(pydantic.BaseModel):
  """Class for a data table column."""

  column_index: int | None
  original_column: str
  column_type: str | None
  mapped_column_path: str | None
  key_column: bool | None


class DataTable(pydantic.BaseModel):
  """Class for a data table."""

  name: str
  resource_name: str | None
  uuid: str | None
  description: str | None
  create_time: str | None
  update_time: str | None
  columns: Sequence[DataTableColumn]
  row_time_to_live: str | None
  rules: Sequence[str] | None
  rule_associations_count: int | None


class DataTableConfigEntry(pydantic.BaseModel):
  """Class for a data table config file entry."""

  name: str
  resource_name: str | None
  uuid: str | None
  description: str | None
  create_time: str | None
  update_time: str | None
  columns: Sequence[DataTableColumn]
  row_time_to_live: str | None
  rules: Sequence[str] | None
  rule_associations_count: int | None


class DataTables:
    """Class used to manage data tables."""

    def __init__(self, data_tables: Sequence[DataTable]):
        """Initialize the DataTables object.

        Args:
            data_tables: A sequence of DataTable objects.
        """
        self.data_tables = data_tables

    @classmethod
    def parse_data_table(cls, data_table: Mapping[str, Any]) -> DataTable:
        """Parse a data table into a DataTable object."""
        columns = data_table.get("columns", [])
        parsed_columns = cls.parse_data_table_columns(columns)

        return DataTable(
            name=data_table.get("name", ""),
            resource_name=data_table.get("resourceName"),
            uuid=data_table.get("uuid"),
            description=data_table.get("description"),
            create_time=data_table.get("createTime"),
            update_time=data_table.get("updateTime"),
            columns=parsed_columns,
            row_time_to_live=data_table.get("rowTimeToLive"),
            rules=data_table.get("rules"),
            rule_associations_count=data_table.get("ruleAssociationsCount")
        )

    @classmethod
    def parse_data_tables(cls, data_tables: Sequence[Mapping[str, Any]]
        ) -> list[DataTable]:
        """Parse a list of data tables into a list of DataTable objects."""
        return [cls.parse_data_table(dt) for dt in data_tables]

    @classmethod
    def load_data_table_config(cls, data_table_config_file: pathlib.Path=
        DATA_TABLE_CONFIG_FILE, data_tables_dir: pathlib.Path=DATA_TABLES_DIR
        ) -> Mapping[str, Any]:
        """Load data table config from file."""
        config = {}

        if data_table_config_file.exists():
            with open(data_table_config_file, "r") as f:
                config = yaml.safe_load(f) or {}

        if data_tables_dir.exists():
            for yaml_file in data_tables_dir.glob("*.yaml"):
                with open(yaml_file, "r") as f:
                    table_data = yaml.safe_load(f) or {}
                    config[yaml_file.stem] = table_data

        return config

    @classmethod
    def parse_data_table_config_entry(cls, data_table_name: str,
        data_table_config_entry: Mapping[str, Any]):
        """Parse a data table config entry into a DataTableConfigEntry object."""
        columns = data_table_config_entry.get("columns", [])
        parsed_columns = cls.parse_data_table_config_entry_columns(columns)

        return DataTableConfigEntry(
            name=data_table_name,
            resource_name=data_table_config_entry.get("resourceName"),
            uuid=data_table_config_entry.get("uuid"),
            description=data_table_config_entry.get("description"),
            create_time=data_table_config_entry.get("createTime"),
            update_time=data_table_config_entry.get("updateTime"),
            columns=parsed_columns,
            row_time_to_live=data_table_config_entry.get("rowTimeToLive"),
            rules=data_table_config_entry.get("rules"),
            rule_associations_count=data_table_config_entry.get("ruleAssociationsCount")
        )

    @classmethod
    def parse_data_table_config_entry_columns(cls, columns: Sequence[
        Mapping[str, Any]]) -> Sequence[DataTableColumn]:
        """Parse a list of data table columns from the local data table config file into a list of DataTableColumn objects.
        """
        parsed_columns = []
        for col in columns:
            parsed_columns.append(DataTableColumn(
                column_index=col.get("columnIndex"),
                original_column=col.get("originalColumn", ""),
                column_type=col.get("columnType"),
                mapped_column_path=col.get("mappedColumnPath"),
                key_column=col.get("keyColumn")
            ))
        return parsed_columns

    @classmethod
    def parse_data_table_columns(cls, columns: Sequence[Mapping[str, Any]]
        ) -> Sequence[DataTableColumn]:
        """Parse a list of data columns retrieved from Google SecOps API into a list of DataTableColumn objects."""
        parsed_columns = []
        for col in columns:
            parsed_columns.append(DataTableColumn(
                column_index=col.get("columnIndex"),
                original_column=col.get("originalColumn", ""),
                column_type=col.get("columnType"),
                mapped_column_path=col.get("mappedColumnPath"),
                key_column=col.get("keyColumn")
            ))
        return parsed_columns

    @classmethod
    def check_data_table_config(cls, config: Mapping[str, Any]):
        """Check data table config file for invalid keys."""
        valid_keys = {
            "name", "resourceName", "uuid", "description", "createTime",
            "updateTime", "columns", "rowTimeToLive", "rules",
            "ruleAssociationsCount"
        }

        for key in config.keys():
            if key not in valid_keys:
                raise DataTableConfigError(
                    f"Invalid key '{key}' found in data table config. "
                    f"Valid keys are: {valid_keys}"
                )

    def dump_data_table_config(self):
        """Dump the configuration and metadata for a collection of data tables."""
        config = {}

        for data_table in self.data_tables:
            table_config = {
                "name": data_table.name,
            }

            if data_table.resource_name:
                table_config["resourceName"] = data_table.resource_name
            if data_table.uuid:
                table_config["uuid"] = data_table.uuid
            if data_table.description:
                table_config["description"] = data_table.description
            if data_table.create_time:
                table_config["createTime"] = data_table.create_time
            if data_table.update_time:
                table_config["updateTime"] = data_table.update_time

            columns = []
            for col in data_table.columns:
                col_dict = {
                    "originalColumn": col.original_column,
                }
                if col.column_index is not None:
                    col_dict["columnIndex"] = col.column_index
                if col.column_type:
                    col_dict["columnType"] = col.column_type
                if col.mapped_column_path:
                    col_dict["mappedColumnPath"] = col.mapped_column_path
                if col.key_column is not None:
                    col_dict["keyColumn"] = col.key_column
                columns.append(col_dict)

            table_config["columns"] = columns

            if data_table.row_time_to_live:
                table_config["rowTimeToLive"] = data_table.row_time_to_live
            if data_table.rules:
                table_config["rules"] = list(data_table.rules)
            if data_table.rule_associations_count is not None:
                table_config["ruleAssociationsCount"] = data_table.rule_associations_count

            config[data_table.name] = table_config

        with open(DATA_TABLE_CONFIG_FILE, "w") as f:
            yaml.dump(config, f, default_flow_style=False, sort_keys=False)

    @classmethod
    def get_remote_data_tables(cls, http_session: requests.AuthorizedSession
        ) -> 'DataTables':
        """Retrieve the latest version of all data tables from Google SecOps."""
        response = list_data_tables(http_session)
        data_tables = cls.parse_data_tables(response)
        return cls(data_tables)

    @classmethod
    def get_remote_data_table_rows(cls, http_session: requests.
        AuthorizedSession, data_table_name: str, data_table_resource_name:
        str, write_to_file: (bool | None)=False) -> Sequence[str | None]:
        """Retrieve the rows for a data table in Google SecOps and optionally write them to a local file.

        Args:
            http_session: Authorized session for HTTP requests.
            data_table_name: The name of the data table.
            data_table_resource_name: The resource name of the data table to update. Format:
                projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}
            write_to_file (optional): Whether to write the rows to a local file.

        Returns:
            A list of data table row values.
        """
        response = list_data_table_rows(http_session, data_table_resource_name)
        row_values = [row.get("values") for row in response]

        if write_to_file:
            output_file = DATA_TABLES_DIR / f"{data_table_name}.csv"
            with open(output_file, "w", newline="") as f:
                writer = csv.writer(f)
                for row in row_values:
                    writer.writerow(row)

        return row_values

    @classmethod
    def compare_data_table_content(cls, data_table_1_row_values: Sequence[
        str], data_table_2_row_values: Sequence[str]) -> bool:
        """Compare the content (row values) of two data tables."""
        if len(data_table_1_row_values) != len(data_table_2_row_values):
            return False

        for row1, row2 in zip(data_table_1_row_values, data_table_2_row_values):
            if row1 != row2:
                return False

        return True

    @classmethod
    def update_remote_data_tables(cls, http_session: requests.
        AuthorizedSession, data_tables_dir: pathlib.Path=DATA_TABLES_DIR,
        data_table_config_file: pathlib.Path=DATA_TABLE_CONFIG_FILE) -> (Mapping
        [str, Sequence[tuple[str, str]]] | None):
        """Update data tables in Google SecOps based on local files."""
        config = cls.load_data_table_config(data_table_config_file, data_tables_dir)
        remote_data_tables = cls.get_remote_data_tables(http_session)
        remote_data_table_dict = {dt.name: dt for dt in remote_data_tables.data_tables}

        results = {}

        for data_table_name, data_table_config in config.items():
            cls.check_data_table_config(data_table_config)
            config_entry = cls.parse_data_table_config_entry(
                data_table_name, data_table_config
            )

            if data_table_name in remote_data_table_dict:
                remote_table = remote_data_table_dict[data_table_name]
                update_data_table(http_session, remote_table.resource_name, config_entry)
                results[data_table_name] = [("updated", config_entry.name)]
            else:
                upload_data_table(http_session, config_entry)
                results[data_table_name] = [("created", config_entry.name)]

        return results

    @classmethod
    def update_remote_data_table_rows(cls, http_session: requests.
        AuthorizedSession, data_table_name: str, data_table_resource_name:
        str, row_values: Sequence[str]):
        """Update the content (rows) for a data table in Google SecOps based on the contents of a local file.

        Args:
            http_session: Authorized session for HTTP requests.
            data_table_name: The name of the data table.
            data_table_resource_name: The resource name of the data table to update. Format:
                projects/{project}/locations/{location}/instances/{instance}/dataTables/{data_table_name}
            row_values: A list of data table row values. Example: [["user1",
                "desktop1"], ["user2", "desktop2"]]

        Returns:
            None.
        """
        rows_json = json.dumps({"rows": row_values})
        bulk_replace_data_table_rows(http_session, data_table_resource_name, rows_json)
