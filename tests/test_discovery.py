"""Tests for Python file discovery and output parsing."""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import Any

import pytest

from pyminette import cli


# --------------------------------------------------------------------------
# discover_files (subprocess is faked)
# --------------------------------------------------------------------------

class TestDiscoverFiles:
    CMD = ["py", "-m", "ruff", "check", "--color", "always", "."]

    def fake_run(
        self,
        monkeypatch: pytest.MonkeyPatch,
        stdout: str,
        returncode: int = 0,
    ) -> list[list[str]]:
        seen: list[list[str]] = []

        def run(cmd: list[str], **_: Any) -> subprocess.CompletedProcess[str]:
            seen.append(cmd)
            return subprocess.CompletedProcess(cmd, returncode, stdout, "")

        monkeypatch.setattr(subprocess, "run", run)
        return seen

    def test_adds_show_files_right_after_check(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen = self.fake_run(monkeypatch, "")
        cli.discover_files(self.CMD, {})
        assert seen == [
            ["py", "-m", "ruff", "check", "--show-files",
             "--color", "always", "."]
        ]

    def test_does_not_modify_the_given_command(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.fake_run(monkeypatch, "")
        cmd = list(self.CMD)
        cli.discover_files(cmd, {})
        assert cmd == self.CMD

    def test_keeps_only_python_files(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.fake_run(monkeypatch, "/r/a.py\n/r/b.pyi\n/r/c.ipynb\n")
        assert cli.discover_files(self.CMD, {}) == [
            Path("/r/a.py"), Path("/r/b.pyi"),
        ]

    def test_strips_color_codes(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.fake_run(monkeypatch, "\033[1m/r/a.py\033[0m\n")
        assert cli.discover_files(self.CMD, {}) == [Path("/r/a.py")]

    def test_no_files_is_an_empty_list(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.fake_run(monkeypatch, "")
        assert cli.discover_files(self.CMD, {}) == []

    def test_ruff_error_means_unknown(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        self.fake_run(monkeypatch, "/r/a.py\n", returncode=2)
        assert cli.discover_files(self.CMD, {}) is None


# --------------------------------------------------------------------------
# files_in_output
# --------------------------------------------------------------------------

class TestFilesInOutput:
    def test_flake8_format(self, repo: Path) -> None:
        out = "./a.py:1:1: F401 'os' imported but unused\n"
        assert cli.files_in_output(out) == {(repo / "a.py").resolve()}

    def test_mypy_format(self, repo: Path) -> None:
        out = "sub/b.py:2: error: Incompatible types  [assignment]\n"
        assert cli.files_in_output(out) == {(repo / "sub/b.py").resolve()}

    def test_ruff_full_format(self, repo: Path) -> None:
        out = "I001 [*] Import block is un-sorted\n --> c.py:1:1\n  |\n"
        assert cli.files_in_output(out) == {(repo / "c.py").resolve()}

    def test_stubs(self, repo: Path) -> None:
        assert cli.files_in_output("d.pyi:3: error: x\n") == {
            (repo / "d.pyi").resolve()
        }

    def test_color_codes_are_ignored(self, repo: Path) -> None:
        out = "\033[1ma.py\033[0m\033[36m:\033[0m1\033[36m:\033[0m1: E1\n"
        assert cli.files_in_output(out) == {(repo / "a.py").resolve()}

    def test_same_name_in_other_directory_is_distinct(
        self, repo: Path
    ) -> None:
        out = "pkg/a.py:1:1: F401\n"
        assert (repo / "a.py").resolve() not in cli.files_in_output(out)

    def test_lines_without_location(self, repo: Path) -> None:
        out = "Found 1 error in 1 file (checked 2 source files)\n"
        assert cli.files_in_output(out) == set()
