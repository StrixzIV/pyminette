"""Tests for config editing, cache, .gitignore and hooks."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest

from pyminette import cli
from conftest import FakeRunCheck, write_global


# --------------------------------------------------------------------------
# edit_config
# --------------------------------------------------------------------------

class TestEditConfig:
    @pytest.fixture(autouse=True)
    def editor(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("VISUAL", raising=False)
        monkeypatch.setenv("EDITOR", "true")  # exits immediately

    def test_creates_a_valid_template(self) -> None:
        path = cli.user_config_path()
        assert cli.edit_config(path) == 0
        assert path.is_file()
        assert cli.load_user_args(path) == {
            "flake8": [], "mypy": [], "ruff": [],
        }

    def test_does_not_overwrite_existing_file(self) -> None:
        path = write_global('[ruff]\nargs = ["--extend-select=B"]\n')
        assert cli.edit_config(path) == 0
        assert "--extend-select=B" in path.read_text()

    def test_visual_beats_editor(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("VISUAL", "true")
        monkeypatch.setenv("EDITOR", "definitely-not-an-editor")
        assert cli.edit_config(cli.user_config_path()) == 0

    def test_editor_with_arguments(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        seen: list[list[str]] = []

        def fake_run(cmd: list[str], **_: Any) -> None:
            seen.append(cmd)

        monkeypatch.setenv("EDITOR", "code --wait")
        monkeypatch.setattr(subprocess, "run", fake_run)
        path = cli.user_config_path()
        cli.edit_config(path)
        assert seen == [["code", "--wait", str(path)]]

    def test_missing_editor_is_an_error(
        self, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        monkeypatch.setenv("EDITOR", "definitely-not-an-editor")
        assert cli.edit_config(cli.user_config_path()) == 1
        assert "pyminette: error" in capsys.readouterr().err

    def test_editor_failure_is_an_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("EDITOR", "false")
        assert cli.edit_config(cli.user_config_path()) == 1

    def test_invalid_content_after_editing_is_reported(
        self, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        def fake_run(cmd: list[str], **_: Any) -> None:
            Path(cmd[-1]).write_text("[nope]\n")

        monkeypatch.setattr(subprocess, "run", fake_run)
        assert cli.edit_config(cli.user_config_path()) == 1
        assert "unknown section 'nope'" in capsys.readouterr().err

    def test_main_dash_e_edits_global_config(self) -> None:
        assert cli.main(["-e"]) == 0
        assert cli.user_config_path().is_file()

    def test_main_dash_el_edits_project_config(self, repo: Path) -> None:
        assert cli.main(["-el"]) == 0
        assert (repo / ".pyminette.toml").is_file()
        assert not cli.user_config_path().exists()


# --------------------------------------------------------------------------
# Cache cleaning
# --------------------------------------------------------------------------

class TestCleanCache:
    def make_cache(self, root: Path) -> Path:
        cache = root / ".pyminette_cache"
        (cache / "mypy" / "3.12").mkdir(parents=True)
        (cache / "ruff").mkdir()
        (cache / "mypy" / "3.12" / "x.json").write_text("{}")
        return cache

    def test_removes_the_cache(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cache = self.make_cache(repo)
        assert cli.clean_cache() == 0
        assert not cache.exists()
        assert "Removed cache" in capsys.readouterr().out

    def test_removes_the_root_cache_from_a_subdirectory(
        self, repo: Path
    ) -> None:
        cache = self.make_cache(repo)
        sub = repo / "src"
        sub.mkdir()
        os.chdir(sub)
        assert cli.clean_cache() == 0
        assert not cache.exists()

    def test_leaves_everything_else_alone(self, repo: Path) -> None:
        self.make_cache(repo)
        (repo / ".mypy_cache").mkdir()  # the user's own mypy runs
        (repo / "a.py").write_text("")
        cli.clean_cache()
        assert (repo / ".mypy_cache").is_dir()
        assert (repo / "a.py").is_file()

    def test_without_cache(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert cli.clean_cache() == 0
        assert "no cache" in capsys.readouterr().out

    def test_error_is_reported(
        self,
        repo: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        self.make_cache(repo)

        def fail(path: Any) -> None:
            raise PermissionError("denied")

        monkeypatch.setattr(shutil, "rmtree", fail)
        assert cli.clean_cache() == 1
        assert "pyminette: error: denied" in capsys.readouterr().err

    def test_main_routes_dash_c(self, repo: Path) -> None:
        cache = self.make_cache(repo)
        assert cli.main(["-c"]) == 0
        assert not cache.exists()

    def test_clean_does_not_run_checks(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        cli.main(["--clean"])
        assert fake.calls == []


# --------------------------------------------------------------------------
# .gitignore
# --------------------------------------------------------------------------

class TestGitignore:
    def gitignore(self, repo: Path) -> Path:
        return repo / ".gitignore"

    def test_creates_gitignore(self, repo: Path) -> None:
        assert cli.add_to_gitignore() == 0
        assert self.gitignore(repo).read_text() == "/.pyminette_cache/\n"

    def test_appends_to_existing(self, repo: Path) -> None:
        self.gitignore(repo).write_text("*.pyc\n")
        cli.add_to_gitignore()
        assert self.gitignore(repo).read_text() == (
            "*.pyc\n/.pyminette_cache/\n"
        )

    def test_adds_missing_final_newline_first(self, repo: Path) -> None:
        self.gitignore(repo).write_text("*.pyc")
        cli.add_to_gitignore()
        assert self.gitignore(repo).read_text() == (
            "*.pyc\n/.pyminette_cache/\n"
        )

    def test_is_idempotent(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        cli.add_to_gitignore()
        capsys.readouterr()
        assert cli.add_to_gitignore() == 0
        assert self.gitignore(repo).read_text() == "/.pyminette_cache/\n"
        assert "already in" in capsys.readouterr().out

    @pytest.mark.parametrize(
        "line",
        [".pyminette_cache", ".pyminette_cache/", "/.pyminette_cache",
         "  /.pyminette_cache/  "],
    )
    def test_existing_variants_count_as_present(
        self, repo: Path, line: str
    ) -> None:
        self.gitignore(repo).write_text(f"{line}\n")
        cli.add_to_gitignore()
        assert self.gitignore(repo).read_text() == f"{line}\n"

    def test_similar_names_do_not_count(self, repo: Path) -> None:
        self.gitignore(repo).write_text(".pyminette_cache_old/\n")
        cli.add_to_gitignore()
        assert "/.pyminette_cache/\n" in self.gitignore(repo).read_text()

    def test_keeps_crlf_line_endings(self, repo: Path) -> None:
        self.gitignore(repo).write_bytes(b"*.pyc\r\n")
        cli.add_to_gitignore()
        assert self.gitignore(repo).read_bytes() == (
            b"*.pyc\r\n/.pyminette_cache/\r\n"
        )

    def test_goes_to_repo_root_from_subdirectory(self, repo: Path) -> None:
        sub = repo / "src"
        sub.mkdir()
        os.chdir(sub)
        cli.add_to_gitignore()
        assert self.gitignore(repo).is_file()
        assert not (sub / ".gitignore").exists()

    def test_remove_keeps_other_lines(self, repo: Path) -> None:
        self.gitignore(repo).write_text(
            "*.pyc\n/.pyminette_cache/\nbuild/\n"
        )
        assert cli.remove_from_gitignore() == 0
        assert self.gitignore(repo).read_text() == "*.pyc\nbuild/\n"

    def test_remove_handles_every_variant(self, repo: Path) -> None:
        self.gitignore(repo).write_text(
            "*.pyc\n.pyminette_cache\n/.pyminette_cache/\n"
        )
        cli.remove_from_gitignore()
        assert self.gitignore(repo).read_text() == "*.pyc\n"

    def test_remove_deletes_a_gitignore_left_empty(self, repo: Path) -> None:
        cli.add_to_gitignore()
        cli.remove_from_gitignore()
        assert not self.gitignore(repo).exists()

    def test_remove_keeps_crlf_line_endings(self, repo: Path) -> None:
        self.gitignore(repo).write_bytes(
            b"*.pyc\r\n/.pyminette_cache/\r\nbuild/\r\n"
        )
        cli.remove_from_gitignore()
        assert self.gitignore(repo).read_bytes() == b"*.pyc\r\nbuild/\r\n"

    def test_remove_when_absent(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        self.gitignore(repo).write_text("*.pyc\n")
        assert cli.remove_from_gitignore() == 0
        assert self.gitignore(repo).read_text() == "*.pyc\n"
        assert "is not in" in capsys.readouterr().out

    def test_remove_without_gitignore(self, repo: Path) -> None:
        assert cli.remove_from_gitignore() == 0
        assert not self.gitignore(repo).exists()

    def test_outside_a_repo(
        self,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        plain = tmp_path / "plain"
        plain.mkdir()
        monkeypatch.chdir(plain)
        if any((p / ".git").exists() for p in plain.parents):
            pytest.skip("tmp directory is inside a git repository")
        assert cli.add_to_gitignore() == 1
        assert cli.remove_from_gitignore() == 1
        assert not (plain / ".gitignore").exists()
        assert "not inside a Git repository" in capsys.readouterr().err

    def test_main_routes_flags(self, repo: Path) -> None:
        assert cli.main(["-gi"]) == 0
        assert self.gitignore(repo).is_file()
        assert cli.main(["-ugi"]) == 0
        assert not self.gitignore(repo).exists()


# --------------------------------------------------------------------------
# Pre-commit hook
# --------------------------------------------------------------------------

class TestPreCommitHook:
    def hook(self, repo: Path) -> Path:
        return repo / ".git" / "hooks" / "pre-commit"

    def test_install_creates_executable_hook(self, git_repo: Path) -> None:
        assert cli.install_pre_commit() == 0
        hook = self.hook(git_repo)
        assert hook.is_file()
        assert os.access(hook, os.X_OK)
        text = hook.read_text()
        assert text.startswith("#!/usr/bin/env bash")
        assert cli.HOOK_MARKER in text

    def test_install_twice_is_fine(self, git_repo: Path) -> None:
        assert cli.install_pre_commit() == 0
        assert cli.install_pre_commit() == 0

    def test_install_refuses_to_overwrite_foreign_hook(
        self, git_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        hook = self.hook(git_repo)
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text("#!/bin/sh\necho mine\n")
        assert cli.install_pre_commit() == 1
        assert hook.read_text() == "#!/bin/sh\necho mine\n"
        assert "wasn't created by pyminette" in capsys.readouterr().err

    def test_uninstall_removes_hook(self, git_repo: Path) -> None:
        cli.install_pre_commit()
        assert cli.uninstall_pre_commit() == 0
        assert not self.hook(git_repo).exists()

    def test_uninstall_without_hook(
        self, git_repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        assert cli.uninstall_pre_commit() == 0
        assert "no pre-commit hook installed" in capsys.readouterr().out

    def test_uninstall_refuses_to_remove_foreign_hook(
        self, git_repo: Path
    ) -> None:
        hook = self.hook(git_repo)
        hook.parent.mkdir(parents=True, exist_ok=True)
        hook.write_text("#!/bin/sh\necho mine\n")
        assert cli.uninstall_pre_commit() == 1
        assert hook.exists()

    def test_outside_a_repo(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        plain = tmp_path / "plain"
        plain.mkdir()
        monkeypatch.chdir(plain)
        monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path))
        assert cli.install_pre_commit() == 1
        assert cli.uninstall_pre_commit() == 1
        assert "not inside a Git repository" in capsys.readouterr().err

    def test_main_routes_flags(self, git_repo: Path) -> None:
        assert cli.main(["-pc"]) == 0
        assert self.hook(git_repo).exists()
        assert cli.main(["-upc"]) == 0
        assert not self.hook(git_repo).exists()
