"""Unit tests for the redaction module."""

from pydtsx_parser.redaction import (
    REDACTION_PLACEHOLDER,
    is_sensitive_attribute,
    is_sensitive_field,
    redact,
)


class TestIsSensitiveField:
    """Tests for is_sensitive_field helper."""

    def test_password_match(self):
        assert is_sensitive_field("password") is True

    def test_password_case_insensitive(self):
        assert is_sensitive_field("Password") is True
        assert is_sensitive_field("PASSWORD") is True

    def test_pwd_match(self):
        assert is_sensitive_field("pwd") is True
        assert is_sensitive_field("Pwd") is True

    def test_orapassword_match(self):
        assert is_sensitive_field("orapassword") is True
        assert is_sensitive_field("OraPassword") is True

    def test_password_substring_match(self):
        """Fields containing 'password' anywhere should match."""
        assert is_sensitive_field("user_password") is True
        assert is_sensitive_field("db_password_field") is True

    def test_non_sensitive_field(self):
        assert is_sensitive_field("username") is False
        assert is_sensitive_field("server_name") is False
        assert is_sensitive_field("connection_string") is False

    def test_empty_field(self):
        assert is_sensitive_field("") is False


class TestIsSensitiveAttribute:
    """Tests for is_sensitive_attribute helper."""

    def test_sensitive_equals_1(self):
        assert is_sensitive_attribute({"Sensitive": "1"}) is True

    def test_dts_sensitive(self):
        assert is_sensitive_attribute({"DTS:Sensitive": "1"}) is True

    def test_ssis_sensitive(self):
        assert is_sensitive_attribute({"SSIS:Sensitive": "1"}) is True

    def test_sensitive_equals_0(self):
        assert is_sensitive_attribute({"Sensitive": "0"}) is False

    def test_no_sensitive_key(self):
        assert is_sensitive_attribute({"name": "test"}) is False

    def test_empty_dict(self):
        assert is_sensitive_attribute({}) is False

    def test_lowercase_namespace_stripped_variant(self):
        """A key like 'IsSensitive' matches none of the three exact literal
        keys checked first, but ends with 'sensitive' case-insensitively —
        the fallback loop must still catch it."""
        assert is_sensitive_attribute({"IsSensitive": "1"}) is True

    def test_lowercase_namespace_stripped_variant_wrong_value(self):
        assert is_sensitive_attribute({"IsSensitive": "0"}) is False


class TestRedact:
    """Tests for the main redact() function."""

    def test_empty_dict(self):
        data = {}
        result, count = redact(data)
        assert result == {}
        assert count == 0

    def test_no_sensitive_data(self):
        data = {
            "name": "MyPackage",
            "version": "1.0",
            "executables": [{"name": "Task1"}],
        }
        result, count = redact(data)
        assert result == data
        assert count == 0

    def test_redact_already_marked_sensitive(self):
        """Elements already marked sensitive by extractors should be redacted."""
        data = {
            "connection_managers": [
                {
                    "object_name": "DB",
                    "properties": {
                        "password": {"value": "secret123", "sensitive": True},
                    },
                }
            ]
        }
        result, count = redact(data)
        assert (
            result["connection_managers"][0]["properties"]["password"]["value"]
            == REDACTION_PLACEHOLDER
        )
        assert (
            result["connection_managers"][0]["properties"]["password"]["sensitive"]
            is True
        )
        assert count == 1

    def test_redact_sensitive_field_by_name(self):
        """Fields named 'password' should be redacted."""
        data = {
            "properties": {
                "password": "mysecret",
                "server_name": "myserver",
            }
        }
        result, count = redact(data)
        assert result["properties"]["password"] == {
            "value": REDACTION_PLACEHOLDER,
            "sensitive": True,
        }
        assert result["properties"]["server_name"] == "myserver"
        assert count == 1

    def test_redact_pwd_field(self):
        """Fields named 'pwd' should be redacted."""
        data = {"config": {"pwd": "topsecret"}}
        result, count = redact(data)
        assert result["config"]["pwd"] == {
            "value": REDACTION_PLACEHOLDER,
            "sensitive": True,
        }
        assert count == 1

    def test_redact_orapassword_field(self):
        """Fields named 'orapassword' should be redacted."""
        data = {"oracle": {"orapassword": "oracle_secret"}}
        result, count = redact(data)
        assert result["oracle"]["orapassword"] == {
            "value": REDACTION_PLACEHOLDER,
            "sensitive": True,
        }
        assert count == 1

    def test_redact_connection_string_with_password(self):
        """Connection strings containing Password= should be redacted."""
        data = {
            "properties": {
                "connection_string": (
                    "Data Source=myserver;"
                    "Initial Catalog=mydb;"
                    "Password=secret123;"
                    "User ID=admin"
                ),
            }
        }
        result, count = redact(data)
        conn_str = result["properties"]["connection_string"]
        assert "secret123" not in conn_str
        assert REDACTION_PLACEHOLDER in conn_str
        assert "Data Source=myserver" in conn_str
        assert f"User ID={REDACTION_PLACEHOLDER}" in conn_str
        # Password and User ID segments are both redacted.
        assert count == 2

    def test_redact_connection_string_with_pwd(self):
        """Connection strings containing pwd= should be redacted."""
        data = {
            "properties": {
                "connection_string": "Server=myserver;pwd=secret;User=admin",
            }
        }
        result, count = redact(data)
        conn_str = result["properties"]["connection_string"]
        assert "secret" not in conn_str
        assert REDACTION_PLACEHOLDER in conn_str
        assert count == 1

    def test_no_redact_column_name_password(self):
        """Column names containing 'PASSWORD' should NOT be redacted."""
        data = {
            "components": [
                {
                    "outputs": [
                        {
                            "output_columns": [
                                {
                                    "ref_id": "col1",
                                    "name": "USER_PASSWORD",
                                    "data_type": "130",
                                    "length": "50",
                                    "precision": "0",
                                    "scale": "0",
                                    "code_page": "0",
                                    "lineage_id": "42",
                                    "error_row_disposition": "FailComponent",
                                    "truncation_row_disposition": "FailComponent",
                                }
                            ]
                        }
                    ]
                }
            ]
        }
        result, count = redact(data)
        col = result["components"][0]["outputs"][0]["output_columns"][0]
        assert col["name"] == "USER_PASSWORD"
        assert count == 0

    def test_no_redact_cached_name_with_pwd(self):
        """Input column cachedName containing 'PWD' should NOT be redacted."""
        data = {
            "components": [
                {
                    "inputs": [
                        {
                            "input_columns": [
                                {
                                    "ref_id": "col1",
                                    "cached_name": "SPASSWORD",
                                    "cached_data_type": "130",
                                    "cached_length": "100",
                                    "cached_precision": "0",
                                    "cached_scale": "0",
                                    "cached_codepage": "0",
                                    "lineage_id": "55",
                                    "external_metadata_column_id": "101",
                                }
                            ]
                        }
                    ]
                }
            ]
        }
        result, count = redact(data)
        col = result["components"][0]["inputs"][0]["input_columns"][0]
        assert col["cached_name"] == "SPASSWORD"
        assert count == 0

    def test_does_not_modify_original(self):
        """redact() should not modify the original dict."""
        data = {"properties": {"password": "secret"}}
        _, _ = redact(data)
        assert data["properties"]["password"] == "secret"

    def test_multiple_redactions_counted(self):
        """Multiple sensitive fields are all counted."""
        data = {
            "conn1": {"password": "s1"},
            "conn2": {"pwd": "s2"},
            "conn3": {"orapassword": "s3"},
        }
        result, count = redact(data)
        assert count == 3

    def test_nested_deep_redaction(self):
        """Deeply nested sensitive fields are found and redacted."""
        data = {
            "level1": {"level2": {"level3": {"level4": {"password": "deep_secret"}}}}
        }
        result, count = redact(data)
        assert result["level1"]["level2"]["level3"]["level4"]["password"] == {
            "value": REDACTION_PLACEHOLDER,
            "sensitive": True,
        }
        assert count == 1

    def test_already_redacted_not_double_counted(self):
        """Values already set to REDACTION_PLACEHOLDER should not be counted again."""
        data = {
            "properties": {
                "password": {"value": REDACTION_PLACEHOLDER, "sensitive": True}
            }
        }
        result, count = redact(data)
        assert count == 0

    def test_redact_returns_correct_count_with_connection_string_and_fields(self):
        """Combined field-name and connection-string redactions are summed."""
        data = {
            "password": "direct_secret",
            "connection_string": "Server=x;Password=y;User=z",
        }
        result, count = redact(data)
        assert count == 2

    def test_already_redacted_leaf_reached_generically_not_double_counted(self):
        """A dict shaped like {"value": PLACEHOLDER, "sensitive": True} reached
        through a non-sensitively-named key (so via the generic "already
        marked sensitive" path at the top of _redact_dict, not the by-field-
        name path) must not be re-counted either."""
        data = {"some_config": {"value": REDACTION_PLACEHOLDER, "sensitive": True}}
        result, count = redact(data)
        assert count == 0
        assert result["some_config"]["value"] == REDACTION_PLACEHOLDER

    def test_empty_connection_string_untouched(self):
        data = {"connection_string": ""}
        result, count = redact(data)
        assert result["connection_string"] == ""
        assert count == 0

    def test_connection_string_without_equals_untouched(self):
        """Not every string field named connection_string is actually
        key=value; malformed/unparseable ones should pass through as-is."""
        data = {"connection_string": "not a key value connection string"}
        result, count = redact(data)
        assert result["connection_string"] == "not a key value connection string"
        assert count == 0

    def test_sensitive_field_dict_without_value_key_replaced_wholesale(self):
        """A sensitively-named field whose value is a dict NOT already shaped
        as {"value": ..., "sensitive": ...} gets replaced entirely, not
        merged into."""
        data = {"password_settings": {"type": "encrypted", "algorithm": "aes256"}}
        result, count = redact(data)
        assert result["password_settings"] == {
            "value": REDACTION_PLACEHOLDER,
            "sensitive": True,
        }
        assert count == 1

    def test_sensitive_field_numeric_value_redacted(self):
        data = {"password_length": 8}
        result, count = redact(data)
        assert result["password_length"] == {
            "value": REDACTION_PLACEHOLDER,
            "sensitive": True,
        }
        assert count == 1

    def test_sensitive_field_boolean_value_redacted(self):
        data = {"password_enabled": True}
        result, count = redact(data)
        assert result["password_enabled"] == {
            "value": REDACTION_PLACEHOLDER,
            "sensitive": True,
        }
        assert count == 1

    def test_sensitive_field_list_value_recurses_instead_of_wrapping(self):
        """A list under a sensitively-named key isn't a single value to
        redact wholesale — it's walked like anything else, so a list of
        plain strings (nothing dict-shaped inside) ends up unchanged."""
        data = {"password_history": ["old_hash_1", "old_hash_2"]}
        result, count = redact(data)
        assert result["password_history"] == ["old_hash_1", "old_hash_2"]
        assert count == 0

    def test_no_redact_column_name_in_derived_columns(self):
        """Derived column names containing PASSWORD should not be redacted."""
        data = {
            "derived_columns": [
                {
                    "column_name": "PASSWORD_HASH",
                    "expression": "HASHBYTES(col)",
                    "data_type": "130",
                    "length": "64",
                    "precision": "0",
                    "scale": "0",
                    "code_page": "0",
                    "is_overwrite": False,
                    "lineage_id": "99",
                }
            ]
        }
        result, count = redact(data)
        assert result["derived_columns"][0]["column_name"] == "PASSWORD_HASH"
        assert count == 0


class TestRedactionHardening:
    """Regression tests for the security-review redaction gaps.

    Covers the shapes that previously survived redact(): api-key/secret/
    token/credential field names, connection strings hiding under
    non-standard keys, component custom_properties entries, and sensitive
    project parameters. Benign neighbours must survive untouched.
    """

    def test_new_sensitive_field_names_match(self):
        assert is_sensitive_field("ApiKey") is True
        assert is_sensitive_field("api_key") is True
        assert is_sensitive_field("access-token") is True
        assert is_sensitive_field("db_secret") is True
        assert is_sensitive_field("credentials") is True
        assert is_sensitive_field("username") is False
        assert is_sensitive_field("server_name") is False

    def test_apikey_secret_token_fields_redacted(self):
        data = {
            "ApiKey": "key-material",
            "secret": "shh",
            "token": "tok",
            "access_key": "ak",
            "credentials": "creds",
        }
        result, count = redact(data)
        for key in data:
            assert result[key] == {"value": REDACTION_PLACEHOLDER, "sensitive": True}
        assert count == 5

    def test_benign_numeric_token_count_survives(self):
        data = {"token_count": 42, "server_name": "db.example.com"}
        result, count = redact(data)
        assert result == data
        assert count == 0

    def test_alt_key_connection_string_redacted(self):
        data = {"CustomConn": "Server=db.example.com;Password=Sup3r;User ID=svc;"}
        result, count = redact(data)
        assert "Sup3r" not in result["CustomConn"]
        assert f"Password={REDACTION_PLACEHOLDER}" in result["CustomConn"]
        assert f"User ID={REDACTION_PLACEHOLDER}" in result["CustomConn"]
        assert "Server=db.example.com" in result["CustomConn"]
        assert count == 2

    def test_component_custom_property_password_redacted(self):
        data = {"custom_properties": [{"name": "Password", "value": "Sup3r"}]}
        result, count = redact(data)
        entry = result["custom_properties"][0]
        assert entry["name"] == "Password"
        assert entry["value"] == REDACTION_PLACEHOLDER
        assert entry["sensitive"] is True
        assert count == 1

    def test_component_custom_property_benign_survives(self):
        data = {"custom_properties": [{"name": "ServerName", "value": "db1"}]}
        result, count = redact(data)
        assert result == data
        assert count == 0

    def test_sensitive_param_default_value_redacted(self):
        data = {"name": "ConnString", "default_value": "Sup3r", "sensitive": True}
        result, count = redact(data)
        assert result["default_value"] == REDACTION_PLACEHOLDER
        assert count == 1

    def test_sql_like_string_survives(self):
        data = {"sql": "SELECT * FROM t WHERE a=1; SELECT 2"}
        result, count = redact(data)
        assert result == data
        assert count == 0

    def test_direct_parser_redacts_sensitive_conmgr(self):
        """parse_conmgr() called directly must not return plaintext secrets."""
        import json
        import os
        import tempfile

        from pydtsx_parser.parsers.conmgr import parse_conmgr

        xml = """<?xml version="1.0"?>
<DTS:ConnectionManager xmlns:DTS="www.microsoft.com/SqlServer/Dts"
  DTS:ObjectName="DB" DTS:DTSID="{EAC9A200-C5EF-45C7-A77B-4840F05C329A}"
  DTS:CreationName="ORACLE">
  <DTS:ObjectData>
    <DTS:ConnectionManager>
      <OraConnectionString>SERVER=myserver:1521/mydb;USERNAME=user1;</OraConnectionString>
      <OraPassword Sensitive="1">encrypted_pwd</OraPassword>
    </DTS:ConnectionManager>
  </DTS:ObjectData>
</DTS:ConnectionManager>"""
        fd, path = tempfile.mkstemp(suffix=".conmgr")
        try:
            os.write(fd, xml.encode("utf-8"))
        finally:
            os.close(fd)
        try:
            dumped = json.dumps(parse_conmgr(path))
        finally:
            os.unlink(path)
        assert "encrypted_pwd" not in dumped
        assert REDACTION_PLACEHOLDER in dumped
