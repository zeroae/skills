"""plugins/antt/bin/antt: the installed antt if there is one, else the npm package through npx."""
import os
import shutil
import subprocess
from pathlib import Path

from conftest import REPO

WRAPPER = REPO / "plugins/antt/bin/antt"


def fake(folder: Path, name: str, says: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    tool = folder / name
    tool.write_text(f'#!/bin/sh\necho "{says} $*"\n')
    tool.chmod(0o755)
    return folder


def run(path: list[Path], *args: str) -> subprocess.CompletedProcess:
    # PATH holds the folders given and no others: no antt, no npx.
    env = {**os.environ, "PATH": os.pathsep.join(map(str, path))}
    return subprocess.run([str(WRAPPER), *args], env=env, capture_output=True, text=True, timeout=10)


def test_an_installed_antt_is_used_with_the_arguments(tmp_path):
    installed = fake(tmp_path / "installed", "antt", "installed")
    fake(tmp_path / "node", "npx", "npx")
    done = run([installed, tmp_path / "node"], "check", "--allow-holes", "src/A file.antt")
    assert done.stdout == "installed check --allow-holes src/A file.antt\n"


def test_the_wrapper_does_not_call_itself(tmp_path):
    installed = fake(tmp_path / "installed", "antt", "installed")
    done = run([WRAPPER.parent, installed], "--version")
    assert done.stdout == "installed --version\n"
    # Also when PATH reaches the wrapper's folder through a link.
    link = tmp_path / "link"
    link.symlink_to(WRAPPER.parent)
    assert run([link, installed], "--version").stdout == "installed --version\n"


def test_another_copy_of_the_wrapper_is_skipped(tmp_path):
    # Two versions of the plugin on one PATH: each took the other for an installed antt, for ever.
    other = tmp_path / "other"
    other.mkdir()
    shutil.copy(WRAPPER, other / "antt")
    node = fake(tmp_path / "node", "npx", "npx")
    assert run([WRAPPER.parent, other, node], "--version").stdout == "npx -y @zeroae/antt --version\n"
    installed = fake(tmp_path / "installed", "antt", "installed")
    assert run([other, WRAPPER.parent, installed], "--version").stdout == "installed --version\n"


def test_without_antt_the_npm_package_is_run_through_npx(tmp_path):
    node = fake(tmp_path / "node", "npx", "npx")
    done = run([WRAPPER.parent, node], "lsp", "--stdio")
    assert done.stdout == "npx -y @zeroae/antt lsp --stdio\n"


def test_without_antt_or_npx_it_says_what_to_install(tmp_path):
    done = run([WRAPPER.parent], "check", "src")
    assert done.returncode == 127
    assert "npm install -g @zeroae/antt" in done.stderr
