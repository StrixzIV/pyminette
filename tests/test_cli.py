"""Tests for pyminette's argument parsing and main entry point."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from pyminette import cli
from conftest import FakeDiscover, FakeRunCheck


# --------------------------------------------------------------------------
# Argument parsing
# --------------------------------------------------------------------------

class TestParser:
    def parse(self, *argv: str) -> Any:
        return cli.build_parser().parse_args(list(argv))

    def test_defaults(self) -> None:
        args = self.parse()
        assert not any(
            (args.pre_commit, args.uninstall_pre_commit, args.edit_config,
             args.edit_local_config, args.docstring, args.pretty,
             args.verbose, args.clean, args.gitignore,
             args.uninstall_gitignore)
        )
        assert args.targets == []

    @pytest.mark.parametrize(
        ("flag", "dest"),
        [
            ("-p", "pretty"), ("--pretty", "pretty"),
            ("-d", "docstring"), ("--docstring", "docstring"),
            ("-v", "verbose"), ("--verbose", "verbose"),
            ("-pc", "pre_commit"), ("--pre-commit", "pre_commit"),
            ("-upc", "uninstall_pre_commit"),
            ("--uninstall-pre-commit", "uninstall_pre_commit"),
            ("-e", "edit_config"), ("--edit-config", "edit_config"),
            ("-el", "edit_local_config"),
            ("--edit-local-config", "edit_local_config"),
            ("-c", "clean"), ("--clean", "clean"),
            ("-gi", "gitignore"), ("--gitignore", "gitignore"),
            ("-ugi", "uninstall_gitignore"),
            ("--uninstall-gitignore", "uninstall_gitignore"),
        ],
    )
    def test_flags(self, flag: str, dest: str) -> None:
        assert getattr(self.parse(flag), dest) is True

    def test_dash_pc_is_not_dash_p_dash_c(self) -> None:
        args = self.parse("-pc")
        assert args.pre_commit and not args.pretty and not args.clean

    def test_dash_upc_is_not_dash_c(self) -> None:
        args = self.parse("-upc")
        assert args.uninstall_pre_commit and not args.clean

    def test_combined_short_flags(self) -> None:
        args = self.parse("-pd")
        assert args.pretty and args.docstring

    def test_verbose_combines_with_other_short_flags(self) -> None:
        args = self.parse("-vp")
        assert args.verbose and args.pretty

    def test_lowercase_v_is_not_version(self) -> None:
        assert self.parse("-v").verbose

    def test_targets(self) -> None:
        assert self.parse("a.py", "src/").targets == ["a.py", "src/"]

    def test_flags_and_targets_mix(self) -> None:
        args = self.parse("-p", "a.py")
        assert args.pretty and args.targets == ["a.py"]

    @pytest.mark.parametrize(
        "pair",
        [("-pc", "-upc"), ("-pc", "-e"), ("-e", "-el"), ("-upc", "-el"),
         ("-c", "-pc"), ("-c", "-gi"), ("-gi", "-ugi"), ("-ugi", "-e")],
    )
    def test_actions_are_mutually_exclusive(
        self, pair: tuple[str, str]
    ) -> None:
        with pytest.raises(SystemExit) as exc:
            self.parse(*pair)
        assert exc.value.code == 2

    def test_unknown_option(self) -> None:
        with pytest.raises(SystemExit):
            self.parse("--nope")

    def test_version(self, capsys: pytest.CaptureFixture[str]) -> None:
        with pytest.raises(SystemExit) as exc:
            self.parse("-V")
        assert exc.value.code == 0
        assert capsys.readouterr().out.startswith("pyminette ")

    def test_help_mentions_every_option_and_config_paths(
        self, capsys: pytest.CaptureFixture[str]
    ) -> None:
        with pytest.raises(SystemExit):
            self.parse("-h")
        out = capsys.readouterr().out
        for text in ("--pretty", "--docstring", "--verbose", "--edit-config",
                     "--edit-local-config", "--clean", "--gitignore",
                     "--uninstall-gitignore", ".pyminette.toml",
                     ".pyminette_cache", str(cli.user_config_path())):
            assert text in out


# --------------------------------------------------------------------------
# main
# --------------------------------------------------------------------------

class TestMain:
    def test_defaults_to_current_directory(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        assert cli.main([]) == 0
        assert fake.cmd("Flake8")[-1] == "."

    def test_targets_are_forwarded(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        cli.main(["a.py", "b.py"])
        assert fake.cmd("Ruff")[-2:] == ["a.py", "b.py"]

    def test_pretty_and_docstring_combine(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        cli.main(["-pd", "."])
        assert fake.names == ["Ruff - Docstrings"]
        assert "--output-format=full" in fake.cmd("Ruff - Docstrings")

    def test_verbose_is_forwarded(
        self, repo: Path, fake: FakeRunCheck
    ) -> None:
        cli.main(["-v"])
        assert fake.verbose is True

    def test_nothing_to_check_exits_0(
        self, repo: Path, fake: FakeRunCheck, discovered: FakeDiscover
    ) -> None:
        discovered.files = []
        assert cli.main([]) == 0
        assert fake.calls == []
