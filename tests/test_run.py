"""Tests for running checks and colorized reporting."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest

from pyminette import cli
from conftest import FakeDiscover, FakeRunCheck, write_global


# --------------------------------------------------------------------------
# run_checks (tools are faked)
# --------------------------------------------------------------------------

class TestRunChecks:
    def test_runs_the_three_checks(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        assert cli.run_checks(["x"], False, False) == 0
        assert fake.names == ["Flake8", "Mypy", "Ruff"]

    def test_docstring_mode_runs_only_docstrings(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        assert cli.run_checks(["x"], True, False) == 0
        assert fake.names == ["Ruff - Docstrings"]

    def test_failure_gives_exit_code_1_but_runs_everything(
        self,
        repo: Path,
        discovered: FakeDiscover,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        recorder = FakeRunCheck(failing=("Flake8",))
        monkeypatch.setattr(cli, "run_check", recorder)
        assert cli.run_checks(["x"], False, False) == 1
        assert recorder.names == ["Flake8", "Mypy", "Ruff"]

    def test_pretty_is_forwarded(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        cli.run_checks(["x"], False, True)
        assert "--show-source" in fake.cmd("Flake8")

    def test_verbose_and_files_are_forwarded(
        self, repo: Path, fake: FakeRunCheck, discovered: FakeDiscover
    ) -> None:
        cli.run_checks(["x"], False, False, True)
        assert fake.verbose is True
        assert fake.files == discovered.files

    def test_not_verbose_by_default(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        cli.run_checks(["x"], False, False)
        assert fake.verbose is False

    def test_nothing_to_check_skips_every_tool(
        self,
        repo: Path,
        fake: FakeRunCheck,
        discovered: FakeDiscover,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        discovered.files = []
        assert cli.run_checks(["src"], False, False) == 0
        assert fake.calls == []
        assert "Nothing to check" in capsys.readouterr().out

    def test_nothing_to_check_in_docstring_mode(
        self, repo: Path, fake: FakeRunCheck, discovered: FakeDiscover
    ) -> None:
        discovered.files = []
        assert cli.run_checks(["src"], True, False) == 0
        assert fake.calls == []

    def test_unknown_files_still_runs_the_checks(
        self, repo: Path, fake: FakeRunCheck, discovered: FakeDiscover
    ) -> None:
        discovered.files = None
        assert cli.run_checks(["x"], False, False) == 0
        assert fake.names == ["Flake8", "Mypy", "Ruff"]
        assert fake.files is None

    def test_discovery_uses_the_ruff_check_command(
        self, repo: Path, fake: FakeRunCheck, discovered: FakeDiscover
    ) -> None:
        write_global('[ruff]\nargs = ["--extend-exclude=build"]\n')
        cli.run_checks(["x"], False, False)
        assert discovered.cmds == [fake.cmd("Ruff")]
        assert "--extend-exclude=build" in discovered.cmds[0]

    def test_docstring_discovery_uses_the_docstring_command(
        self, repo: Path, fake: FakeRunCheck, discovered: FakeDiscover
    ) -> None:
        cli.run_checks(["x"], True, False)
        assert discovered.cmds == [fake.cmd("Ruff - Docstrings")]

    def test_no_config_means_no_message(
        self,
        repo: Path,
        fake: FakeRunCheck,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        cli.run_checks(["x"], False, False)
        assert "custom rules" not in capsys.readouterr().out

    def test_global_config_is_applied(
        self,
        repo: Path,
        fake: FakeRunCheck,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        path = write_global('[ruff]\nargs = ["--extend-select=B"]\n')
        cli.run_checks(["x"], False, False)
        assert "--extend-select=B" in fake.cmd("Ruff")
        assert f"Using custom rules from {path}" in capsys.readouterr().out

    def test_project_config_is_applied(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        (repo / ".pyminette.toml").write_text(
            '[mypy]\nargs = ["--disallow-any-explicit"]\n'
        )
        cli.run_checks(["x"], False, False)
        assert "--disallow-any-explicit" in fake.cmd("Mypy")

    def test_project_config_is_applied_from_subdirectory(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        (repo / ".pyminette.toml").write_text(
            '[mypy]\nargs = ["--disallow-any-explicit"]\n'
        )
        sub = repo / "src"
        sub.mkdir()
        os.chdir(sub)
        cli.run_checks(["x"], False, False)
        assert "--disallow-any-explicit" in fake.cmd("Mypy")

    def test_project_args_come_after_global_args(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        write_global('[mypy]\nargs = ["--from-global"]\n')
        (repo / ".pyminette.toml").write_text(
            '[mypy]\nargs = ["--from-project"]\n'
        )
        cli.run_checks(["x"], False, False)
        cmd = fake.cmd("Mypy")
        assert cmd.index("--from-global") < cmd.index("--from-project")

    def test_flake8_lists_from_both_files_are_merged(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        write_global('[flake8]\nargs = ["--extend-ignore=F401"]\n')
        (repo / ".pyminette.toml").write_text(
            '[flake8]\nargs = ["--extend-ignore", "W291"]\n'
        )
        cli.run_checks(["x"], False, False)
        cmd = fake.cmd("Flake8")
        assert cmd.count("--extend-ignore=F401,W291") == 1
        assert "--extend-ignore=F401" not in cmd

    def test_docstring_mode_ignores_custom_config(
        self,
        repo: Path,
        fake: FakeRunCheck,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        write_global('[ruff]\nargs = ["--extend-select=B"]\n')
        cli.run_checks(["x"], True, False)
        assert "--extend-select=B" not in fake.cmd("Ruff - Docstrings")
        assert "custom rules" not in capsys.readouterr().out

    def test_invalid_config_aborts_with_code_2(
        self,
        repo: Path,
        fake: FakeRunCheck,
        discovered: FakeDiscover,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        (repo / ".pyminette.toml").write_text('[black]\nargs = []\n')
        assert cli.run_checks(["x"], False, False) == 2
        assert fake.calls == []
        assert discovered.cmds == []
        err = capsys.readouterr().err
        assert "pyminette: error" in err
        assert ".pyminette.toml" in err

    def test_broken_toml_aborts_with_code_2(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        write_global("[flake8\n")
        assert cli.run_checks(["x"], False, False) == 2
        assert fake.calls == []

    def test_mypy_force_color_only_with_color(
        self,
        repo: Path,
        discovered: FakeDiscover,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        seen: list[dict[str, str]] = []

        def spy(name: str, cmd: list[str], env: dict[str, str], style: Any,
                *_: Any) -> bool:
            seen.append(env)
            return True

        monkeypatch.setattr(cli, "run_check", spy)
        monkeypatch.setattr(cli, "color_enabled", lambda: True)
        cli.run_checks(["x"], False, False)
        assert seen[0]["MYPY_FORCE_COLOR"] == "1"


# --------------------------------------------------------------------------
# run_check and color handling
# --------------------------------------------------------------------------

class TestRunCheck:
    def run(
        self,
        code: str,
        files: list[Path] | None = None,
        verbose: bool = False,
    ) -> bool:
        return cli.run_check(
            "Demo", [sys.executable, "-c", code], os.environ.copy(),
            cli.Style(False), files, verbose,
        )

    def test_success(self, capsys: pytest.CaptureFixture[str]) -> None:
        ok = cli.run_check(
            "Demo", [sys.executable, "-c", "pass"], os.environ.copy(),
            cli.Style(False),
        )
        assert ok
        assert capsys.readouterr().out == "✓ Demo OK\n"

    def test_failure_prints_tool_output(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = "import sys; print('boom'); sys.exit(1)"
        assert not self.run(code)
        out = capsys.readouterr().out
        assert "✗ Demo failed" in out
        assert "boom" in out

    def test_stderr_is_captured_too(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = "import sys; print('oops', file=sys.stderr); sys.exit(1)"
        self.run(code)
        assert "oops" in capsys.readouterr().out

    def test_mypy_with_nothing_left_is_skipped(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = (
            "import sys; print(\"There are no .py[i] files in directory "
            "'.'\"); sys.exit(2)"
        )
        assert self.run(code)
        out = capsys.readouterr().out
        assert "Demo skipped (nothing to check)" in out
        assert "failed" not in out

    def test_other_exit_code_2_still_fails(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert not self.run("import sys; print('usage'); sys.exit(2)")
        assert "✗ Demo failed" in capsys.readouterr().out


class TestRunCheckVerbose:
    FILES = [Path("a.py"), Path("sub/b.py")]

    def run(self, code: str, verbose: bool = True) -> bool:
        return cli.run_check(
            "Demo", [sys.executable, "-c", code], os.environ.copy(),
            cli.Style(False), self.FILES, verbose,
        )

    def test_success_lists_every_file(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert self.run("pass")
        assert capsys.readouterr().out == (
            "✓ Demo OK\n"
            "    ✓ a.py\n"
            "    ✓ sub/b.py\n"
        )

    def test_failure_marks_the_failing_file(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = "import sys; print('sub/b.py:3: error: boom'); sys.exit(1)"
        assert not self.run(code)
        out = capsys.readouterr().out
        assert out == (
            "✗ Demo failed\n"
            "    ✓ a.py\n"
            "    ✗ sub/b.py\n"
            "sub/b.py:3: error: boom\n"
        )

    def test_failure_without_a_location_lists_nothing(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = "import sys; print('bad config'); sys.exit(1)"
        self.run(code)
        out = capsys.readouterr().out
        assert "✓ a.py" not in out
        assert "bad config" in out

    def test_error_in_an_unlisted_file_lists_nothing(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        code = "import sys; print('dep.py:1: error: x'); sys.exit(1)"
        self.run(code)
        assert "✓ a.py" not in capsys.readouterr().out

    def test_not_verbose_lists_nothing(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self.run("pass", verbose=False)
        assert capsys.readouterr().out == "✓ Demo OK\n"

    def test_verbose_without_known_files_lists_nothing(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cli.run_check(
            "Demo", [sys.executable, "-c", "pass"], os.environ.copy(),
            cli.Style(False), None, True,
        )
        assert capsys.readouterr().out == "✓ Demo OK\n"


class TestColor:
    def test_style_disabled_is_empty(self) -> None:
        style = cli.Style(False)
        assert (style.green, style.red, style.bold, style.reset) == (
            "", "", "", ""
        )

    def test_style_enabled_has_codes(self) -> None:
        style = cli.Style(True)
        assert style.green.startswith("\033[")
        assert style.reset == "\033[0m"

    def test_mark(self) -> None:
        assert cli.Style(False).mark(True) == "✓"
        assert cli.Style(False).mark(False) == "✗"
        assert cli.Style(True).mark(True) == "\033[32m✓\033[0m"
        assert cli.Style(True).mark(False) == "\033[31m✗\033[0m"

    def test_no_color_env_disables(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
        assert cli.color_enabled()
        monkeypatch.setenv("NO_COLOR", "1")
        assert not cli.color_enabled()

    def test_not_a_tty_disables(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setattr(sys.stdout, "isatty", lambda: False)
        assert not cli.color_enabled()
