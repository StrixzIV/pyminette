"""Tests for building the flake8/mypy/ruff command lines."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from pyminette import cli


# --------------------------------------------------------------------------
# build_checks
# --------------------------------------------------------------------------

class TestBuildChecks:
    def build(
        self,
        pretty: bool = False,
        extra: dict[str, list[str]] | None = None,
        color: bool = False,
    ) -> dict[str, list[str]]:
        return dict(cli.build_checks(["t.py"], color, pretty, extra or {}))

    def test_names_and_order(self) -> None:
        names = [n for n, _ in cli.build_checks(["."], False, False, {})]
        assert names == ["Flake8", "Mypy", "Ruff", "Ruff - Docstrings"]

    def test_targets_come_last(self) -> None:
        for cmd in self.build(extra={"ruff": ["--x"]}).values():
            assert cmd[-1] == "t.py"

    def test_default_is_not_pretty(self) -> None:
        checks = self.build()
        assert "--show-source" not in checks["Flake8"]
        assert "--pretty" not in checks["Mypy"]
        assert "--output-format=concise" in checks["Ruff"]
        assert "--output-format=concise" in checks["Ruff - Docstrings"]

    def test_pretty(self) -> None:
        checks = self.build(pretty=True)
        assert "--show-source" in checks["Flake8"]
        assert "--pretty" in checks["Mypy"]
        assert "--output-format=full" in checks["Ruff"]
        assert "--output-format=full" in checks["Ruff - Docstrings"]

    def test_pretty_flags_do_not_leak_between_tools(self) -> None:
        checks = self.build(pretty=True)
        assert "--pretty" not in checks["Flake8"]
        assert "--show-source" not in checks["Mypy"]
        assert "--show-source" not in checks["Ruff"]

    def test_color_modes(self) -> None:
        on = self.build(color=True)
        off = self.build(color=False)
        assert on["Flake8"][on["Flake8"].index("--color") + 1] == "always"
        assert off["Flake8"][off["Flake8"].index("--color") + 1] == "never"
        assert on["Ruff"][on["Ruff"].index("--color") + 1] == "always"

    def test_user_args_are_applied_to_their_tool_only(self) -> None:
        checks = self.build(
            extra={
                "flake8": ["--max-complexity=10"],
                "mypy": ["--disallow-any-explicit"],
                "ruff": ["--extend-select=B"],
            }
        )
        assert "--max-complexity=10" in checks["Flake8"]
        assert "--disallow-any-explicit" in checks["Mypy"]
        assert "--extend-select=B" in checks["Ruff"]
        assert "--max-complexity=10" not in checks["Mypy"]
        assert "--extend-select=B" not in checks["Flake8"]

    def test_user_args_come_after_bundled_config(self) -> None:
        # later flags win, so users can override the bundled defaults
        cmd = self.build(extra={"ruff": ["--extend-select=B"]})["Ruff"]
        assert cmd.index("--config") < cmd.index("--extend-select=B")

    def test_docstring_check_ignores_user_args(self) -> None:
        checks = self.build(extra={"ruff": ["--extend-select=B"]})
        assert "--extend-select=B" not in checks["Ruff - Docstrings"]

    def test_docstring_check_is_isolated(self) -> None:
        cmd = self.build()["Ruff - Docstrings"]
        assert "--isolated" in cmd
        assert cmd[cmd.index("--select") + 1] == "D101,D102,D103"

    def test_tools_run_from_our_interpreter(self) -> None:
        for cmd in self.build().values():
            assert cmd[0] == sys.executable

    def test_bundled_config_is_used(self) -> None:
        checks = self.build()
        assert str(cli.CONFIG) in checks["Mypy"]
        assert str(cli.CONFIG) in checks["Ruff"]
        assert "--max-line-length=79" in checks["Flake8"]

    def test_flake8_ignores_other_config_files(self) -> None:
        cmd = self.build()["Flake8"]
        assert "--isolated" in cmd
        assert "--config" not in cmd

    def test_flake8_user_args_come_after_bundled_options(self) -> None:
        cmd = self.build(extra={"flake8": ["--max-line-length=100"]})["Flake8"]
        assert cmd.index("--max-line-length=79") < cmd.index(
            "--max-line-length=100"
        )

    def test_caches_go_to_the_project_cache_dir(self, repo: Path) -> None:
        checks = self.build()
        cache = repo / ".pyminette_cache"
        for name, sub in (("Mypy", "mypy"), ("Ruff", "ruff"),
                          ("Ruff - Docstrings", "ruff")):
            cmd = checks[name]
            assert cmd[cmd.index("--cache-dir") + 1] == str(cache / sub)

    def test_flake8_has_no_cache_option(self) -> None:
        assert "--cache-dir" not in self.build()["Flake8"]


# --------------------------------------------------------------------------
# project_python
# --------------------------------------------------------------------------

class TestProjectPython:
    def test_uses_virtual_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("VIRTUAL_ENV", "/some/venv")
        assert cli.project_python() == str(Path("/some/venv/bin/python"))

    def test_falls_back_without_virtual_env(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("VIRTUAL_ENV", raising=False)
        assert cli.project_python()
