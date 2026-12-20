"""Tests for configuration loading and bundled rule defaults."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from pyminette import cli


# --------------------------------------------------------------------------
# merge_flake8_lists
# --------------------------------------------------------------------------

class TestMergeFlake8Lists:
    def test_merges_equals_form(self) -> None:
        args = ["--extend-ignore=F401", "--extend-ignore=W291"]
        assert cli.merge_flake8_lists(args) == ["--extend-ignore=F401,W291"]

    def test_merges_separate_value_form(self) -> None:
        args = ["--extend-ignore", "F401", "--extend-ignore=W291"]
        assert cli.merge_flake8_lists(args) == ["--extend-ignore=F401,W291"]

    def test_keeps_select_and_ignore_separate(self) -> None:
        args = ["--extend-select=B", "--extend-ignore=E501"]
        assert sorted(cli.merge_flake8_lists(args)) == [
            "--extend-ignore=E501",
            "--extend-select=B",
        ]

    def test_leaves_other_arguments_alone(self) -> None:
        args = ["--max-complexity=10", "--extend-ignore=F401"]
        assert cli.merge_flake8_lists(args) == [
            "--max-complexity=10",
            "--extend-ignore=F401",
        ]

    def test_no_lists_is_unchanged(self) -> None:
        assert cli.merge_flake8_lists(["--max-complexity=10"]) == [
            "--max-complexity=10"
        ]

    def test_empty(self) -> None:
        assert cli.merge_flake8_lists([]) == []

    def test_dangling_option_does_not_crash(self) -> None:
        assert cli.merge_flake8_lists(["--extend-ignore"]) == [
            "--extend-ignore="
        ]


# --------------------------------------------------------------------------
# load_user_args
# --------------------------------------------------------------------------

class TestLoadUserArgs:
    def load(self, tmp_path: Path, content: str) -> dict[str, list[str]]:
        path = tmp_path / "config.toml"
        path.write_text(content)
        return cli.load_user_args(path)

    def test_valid(self, tmp_path: Path) -> None:
        result = self.load(
            tmp_path,
            '[flake8]\nargs = ["--max-complexity=10"]\n'
            '[ruff]\nargs = ["--extend-select=B"]\n',
        )
        assert result == {
            "flake8": ["--max-complexity=10"],
            "ruff": ["--extend-select=B"],
        }

    def test_empty_file(self, tmp_path: Path) -> None:
        assert self.load(tmp_path, "") == {}

    def test_section_without_args(self, tmp_path: Path) -> None:
        assert self.load(tmp_path, "[mypy]\n") == {"mypy": []}

    def test_unknown_tool(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="unknown section 'black'"):
            self.load(tmp_path, '[black]\nargs = ["--check"]\n')

    def test_unknown_key(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="only accepts"):
            self.load(tmp_path, '[ruff]\nselect = ["B"]\n')

    def test_args_not_a_list(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="only accepts"):
            self.load(tmp_path, '[ruff]\nargs = "--extend-select=B"\n')

    def test_args_not_strings(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError, match="only accepts"):
            self.load(tmp_path, "[ruff]\nargs = [1, 2]\n")

    def test_top_level_key_is_rejected(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError):
            self.load(tmp_path, 'args = ["x"]\n')

    def test_invalid_toml(self, tmp_path: Path) -> None:
        with pytest.raises(ValueError):  # TOMLDecodeError is a ValueError
            self.load(tmp_path, "[flake8\n")


# --------------------------------------------------------------------------
# Config locations
# --------------------------------------------------------------------------

class TestConfigPaths:
    def test_user_config_uses_xdg(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
        assert cli.user_config_path() == (
            tmp_path / "xdg" / "pyminette" / "custom_config.toml"
        )

    def test_user_config_falls_back_to_home(
        self, isolated_env: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv("XDG_CONFIG_HOME")
        assert cli.user_config_path() == (
            isolated_env / ".config" / "pyminette" / "custom_config.toml"
        )

    def test_project_root_is_nearest_git_dir(self, repo: Path) -> None:
        sub = repo / "a" / "b"
        sub.mkdir(parents=True)
        os.chdir(sub)
        assert cli.project_root() == repo

    def test_project_root_without_git_is_cwd(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        plain = tmp_path / "plain"
        plain.mkdir()
        monkeypatch.chdir(plain)
        # tmp_path lives outside any repo, so no .git is found above it
        if any((p / ".git").exists() for p in plain.parents):
            pytest.skip("tmp directory is inside a git repository")
        assert cli.project_root() == plain

    def test_git_root_from_subdirectory(self, repo: Path) -> None:
        sub = repo / "a"
        sub.mkdir()
        os.chdir(sub)
        assert cli.git_root() == repo

    def test_git_root_outside_a_repo(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        plain = tmp_path / "plain"
        plain.mkdir()
        monkeypatch.chdir(plain)
        if any((p / ".git").exists() for p in plain.parents):
            pytest.skip("tmp directory is inside a git repository")
        assert cli.git_root() is None

    def test_cache_is_at_repo_root(self, repo: Path) -> None:
        sub = repo / "src"
        sub.mkdir()
        os.chdir(sub)
        assert cli.cache_root() == repo / ".pyminette_cache"

    def test_project_config_default_location_is_repo_root(
        self, repo: Path
    ) -> None:
        sub = repo / "src"
        sub.mkdir()
        os.chdir(sub)
        assert cli.project_config_path() == repo / ".pyminette.toml"

    def test_project_config_found_from_subdirectory(
        self, repo: Path
    ) -> None:
        config = repo / ".pyminette.toml"
        config.write_text("")
        sub = repo / "src" / "deep"
        sub.mkdir(parents=True)
        os.chdir(sub)
        assert cli.project_config_path() == config

    def test_nearest_project_config_wins(self, repo: Path) -> None:
        (repo / ".pyminette.toml").write_text("")
        sub = repo / "sub"
        sub.mkdir()
        nearest = sub / ".pyminette.toml"
        nearest.write_text("")
        os.chdir(sub)
        assert cli.project_config_path() == nearest

    def test_search_stops_at_repo_root(
        self, tmp_path: Path, repo: Path
    ) -> None:
        (tmp_path / ".pyminette.toml").write_text("")  # above the repo
        assert cli.project_config_path() == repo / ".pyminette.toml"


# --------------------------------------------------------------------------
# Bundled config
# --------------------------------------------------------------------------

class TestBundledConfig:
    def test_is_a_single_pyproject_file(self) -> None:
        # ruff only reads [tool.ruff] from a file named pyproject.toml
        assert cli.CONFIG.name == "pyproject.toml"
        assert cli.CONFIG.is_file()

    def test_has_a_table_for_every_tool(self) -> None:
        assert set(cli.TOOLS) <= set(cli.load_bundled_config())

    def test_old_config_files_are_gone(self) -> None:
        names = {path.name for path in cli.CONFIG.parent.iterdir()}
        assert "pyminette.cfg" not in names
        assert "pyminette_ruff.toml" not in names

    def test_bundled_flake8_options(self) -> None:
        args = cli.flake8_args(cli.load_bundled_config()["flake8"])
        assert "--max-line-length=79" in args
        assert "--max-complexity=10" in args
        assert "--exclude=.*/,.*,__pycache__/" in args


class TestFlake8Args:
    def test_scalars(self) -> None:
        assert cli.flake8_args({"max-line-length": 79}) == [
            "--max-line-length=79"
        ]

    def test_lists_are_joined_with_commas(self) -> None:
        assert cli.flake8_args({"extend-ignore": ["E203", "W503"]}) == [
            "--extend-ignore=E203,W503"
        ]

    def test_true_is_a_bare_flag(self) -> None:
        assert cli.flake8_args({"show-source": True}) == ["--show-source"]

    def test_false_is_left_out(self) -> None:
        assert cli.flake8_args({"show-source": False}) == []

    def test_underscores_become_dashes(self) -> None:
        assert cli.flake8_args({"max_complexity": 5}) == [
            "--max-complexity=5"
        ]

    def test_empty(self) -> None:
        assert cli.flake8_args({}) == []
