"""Integration tests against the real flake8/mypy/ruff."""

from __future__ import annotations

from pathlib import Path

import pytest

from pyminette import cli

# --------------------------------------------------------------------------
# Integration: the real tools (slower; run with `pytest -m integration`)
# --------------------------------------------------------------------------

CLEAN = '''"""A clean module."""


def add(a: int, b: int) -> int:
    """Add two numbers."""
    return a + b
'''

DIRTY = '''import os


def peek(obj):
    return obj._secret
'''


@pytest.mark.integration
class TestRealTools:
    def test_clean_file_passes(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "ok.py").write_text(CLEAN)
        code = cli.main(["ok.py"])
        out = capsys.readouterr().out
        assert code == 0, out
        for name in ("Flake8", "Mypy", "Ruff"):
            assert f"{name}" in out and "OK" in out

    def test_dirty_file_fails(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "bad.py").write_text(DIRTY)
        assert cli.main(["bad.py"]) == 1
        out = capsys.readouterr().out
        assert "✗ Flake8 failed" in out
        assert "✗ Mypy failed" in out
        assert "✗ Ruff failed" in out
        assert "SLF001" in out

    def test_docstring_mode(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "nodoc.py").write_text("def f():\n    return 1\n")
        assert cli.main(["-d", "nodoc.py"]) == 1
        out = capsys.readouterr().out
        assert "D103" in out
        assert "Flake8" not in out

    def test_pretty_shows_source(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "bad.py").write_text(DIRTY)
        cli.main(["bad.py"])
        plain = capsys.readouterr().out
        cli.main(["-p", "bad.py"])
        pretty = capsys.readouterr().out
        assert len(pretty) > len(plain)
        assert "import os" in pretty
        assert "-->" in pretty  # ruff's full output format

    def test_custom_rule_makes_a_clean_file_fail(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        no_docstring = CLEAN.replace('"""A clean module."""\n', "")
        (repo / "ok.py").write_text(no_docstring)
        assert cli.main(["ok.py"]) == 0, capsys.readouterr().out
        (repo / ".pyminette.toml").write_text(
            '[ruff]\nargs = ["--extend-select=D100"]\n'
        )
        capsys.readouterr()
        assert cli.main(["ok.py"]) == 1
        assert "D100" in capsys.readouterr().out

    def test_caches_go_to_pyminette_cache(self, repo: Path) -> None:
        (repo / "ok.py").write_text(CLEAN)
        cli.main(["ok.py"])
        assert (repo / ".pyminette_cache" / "mypy").is_dir()
        assert (repo / ".pyminette_cache" / "ruff").is_dir()
        assert not (repo / ".mypy_cache").exists()
        assert not (repo / ".ruff_cache").exists()
        assert cli.main(["-c"]) == 0
        assert not (repo / ".pyminette_cache").exists()

    def test_bundled_flake8_options_apply(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        long_line = CLEAN + f"\nX = {'1' * 80}\n"
        (repo / "long.py").write_text(long_line)
        assert cli.main(["long.py"]) == 1
        assert "E501" in capsys.readouterr().out

    def test_hidden_directories_are_excluded(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "ok.py").write_text(CLEAN)
        (repo / ".venv").mkdir()
        (repo / ".venv" / "bad.py").write_text(DIRTY)
        code = cli.main([])
        assert code == 0, capsys.readouterr().out

    def test_folder_without_python_files(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "sub").mkdir()
        (repo / "sub" / "notes.txt").write_text("hello\n")
        assert cli.main([]) == 0
        out = capsys.readouterr().out
        assert "Nothing to check" in out
        assert "Mypy" not in out

    def test_folder_with_only_excluded_files(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "build").mkdir()
        (repo / "build" / "bad.py").write_text(DIRTY)
        (repo / ".pyminette.toml").write_text(
            '[ruff]\nargs = ["--extend-exclude=build"]\n'
        )
        assert cli.main([]) == 0
        assert "Nothing to check" in capsys.readouterr().out

    def test_verbose_lists_files(
        self, repo: Path, capsys: pytest.CaptureFixture[str]
    ) -> None:
        (repo / "ok.py").write_text(CLEAN)
        (repo / "bad.py").write_text(DIRTY)
        assert cli.main(["-v"]) == 1
        out = capsys.readouterr().out
        assert "✗ bad.py" in out
        assert "✓ ok.py" in out
