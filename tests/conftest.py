"""Shared fixtures and fakes for the pyminette test suite."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pyminette import cli


HAS_GIT = shutil.which("git") is not None


# --------------------------------------------------------------------------
# Fixtures
# --------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def isolated_env(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Never touch the real home directory or the real global config."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home / ".config"))
    monkeypatch.delenv("NO_COLOR", raising=False)
    return home


@pytest.fixture
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A fake repo root (just a .git directory) used as the cwd."""
    root = tmp_path / "repo"
    (root / ".git").mkdir(parents=True)
    monkeypatch.chdir(root)
    return root


@pytest.fixture
def git_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A real git repository, for the pre-commit hook tests."""
    if not HAS_GIT:
        pytest.skip("git is not installed")
    root = tmp_path / "gitrepo"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    monkeypatch.chdir(root)
    return root


def write_global(content: str) -> Path:
    path = cli.user_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


class FakeDiscover:
    """Replaces cli.discover_files and records the ruff command it got."""

    def __init__(self, files: list[Path] | None) -> None:
        self.files = files
        self.cmds: list[list[str]] = []

    def __call__(
        self, cmd: list[str], env: dict[str, str]
    ) -> list[Path] | None:
        self.cmds.append(cmd)
        return self.files


@pytest.fixture
def discovered(monkeypatch: pytest.MonkeyPatch) -> FakeDiscover:
    """Pretend ruff found one Python file, so the checks always run."""
    recorder = FakeDiscover([Path("x.py")])
    monkeypatch.setattr(cli, "discover_files", recorder)
    return recorder


class FakeRunCheck:
    """Replaces cli.run_check and records what would have been run."""

    def __init__(self, failing: tuple[str, ...] = ()) -> None:
        self.calls: list[tuple[str, list[str]]] = []
        self.failing = failing
        self.files: list[Path] | None = None
        self.verbose = False

    def __call__(
        self,
        name: str,
        cmd: list[str],
        env: dict[str, str],
        style: Any,
        files: list[Path] | None = None,
        verbose: bool = False,
    ) -> bool:
        self.calls.append((name, cmd))
        self.files = files
        self.verbose = verbose
        return name not in self.failing

    def cmd(self, name: str) -> list[str]:
        return dict(self.calls)[name]

    @property
    def names(self) -> list[str]:
        return [name for name, _ in self.calls]


@pytest.fixture
def fake(
    monkeypatch: pytest.MonkeyPatch, discovered: FakeDiscover
) -> FakeRunCheck:
    recorder = FakeRunCheck()
    monkeypatch.setattr(cli, "run_check", recorder)
    return recorder
