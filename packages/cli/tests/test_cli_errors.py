"""The CLI reports library errors without a traceback."""

from __future__ import annotations

from pathlib import Path

import pytest
from spectra_io_cli.main import main


def test_version(capsys: pytest.CaptureFixture[str]) -> None:
    with pytest.raises(SystemExit) as exit_info:
        main(["--version"])

    assert exit_info.value.code == 0
    assert capsys.readouterr().out.strip().startswith("spectra-io ")


def test_missing_file_is_reported_on_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["info", str(tmp_path / "missing.csv")])

    captured = capsys.readouterr()
    assert code == 1
    assert "cannot read" in captured.err
    assert "Traceback" not in captured.err


def test_directory_without_a_plugin_is_reported_on_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    plain = tmp_path / "plain"
    plain.mkdir()

    code = main(["convert", str(plain), str(tmp_path / "out.csv")])

    captured = capsys.readouterr()
    assert code == 1
    assert "Traceback" not in captured.err
