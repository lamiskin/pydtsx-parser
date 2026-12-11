"""Smoke tests for ``python -m pydtsx_parser`` (__main__ entry point)."""

import json
import runpy
import sys

import pytest

MINIMAL_DTSX = (
    '<?xml version="1.0"?>\n'
    '<DTS:Executable xmlns:DTS="www.microsoft.com/SqlServer/Dts" '
    'DTS:refId="Package" DTS:CreationName="Microsoft.Package" '
    'DTS:ObjectName="TestPackage" DTS:DTSID="{TEST-GUID}">'
    "</DTS:Executable>"
)


class TestMainModule:
    """The __main__ shim must delegate to cli.main and propagate its exit code."""

    def test_module_parses_file_to_stdout(self, tmp_path, capsys, monkeypatch):
        from pydtsx_parser import __version__

        dtsx_file = tmp_path / "Package.dtsx"
        dtsx_file.write_text(MINIMAL_DTSX, encoding="utf-8")
        monkeypatch.setattr(sys, "argv", ["pydtsx_parser", str(dtsx_file)])

        with pytest.raises(SystemExit) as excinfo:
            runpy.run_module("pydtsx_parser", run_name="__main__")

        assert excinfo.value.code == 0
        result = json.loads(capsys.readouterr().out)
        assert result["file_type"] == "dtsx_package"
        assert result["parser_version"] == __version__

    def test_module_help_exits_zero(self, capsys, monkeypatch):
        monkeypatch.setattr(sys, "argv", ["pydtsx_parser", "--help"])

        with pytest.raises(SystemExit) as excinfo:
            runpy.run_module("pydtsx_parser", run_name="__main__")

        assert excinfo.value.code == 0
        assert "usage:" in capsys.readouterr().out
