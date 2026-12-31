"""plugins/antt/bin/antt: project-local node_modules/.bin/antt, else installed on PATH, else npx."""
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


def run(
    path: list[Path],
    *args: str,
    cwd: Path | None = None,
    extra_env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess:
    # PATH holds the folders given and no others: no antt, no npx.
    env = {**os.environ, "PATH": os.pathsep.join(map(str, path)), **(extra_env or {})}
    return subprocess.run(
        [str(WRAPPER), *args],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=10,
    )


def test_local_node_modules_antt_wins_over_path_and_npx(tmp_path):
    project = tmp_path / "repo"
    sub = project / "packages" / "proofs"
    sub.mkdir(parents=True)
    fake(project / "node_modules" / ".bin", "antt", "local")
    installed = fake(tmp_path / "installed", "antt", "installed")
    node = fake(tmp_path / "node", "npx", "npx")

    # Works from the project root and from nested subdirectories, even with a stale PWD env var.
    assert run([installed, node], "check", "src", cwd=project).stdout == "local check src\n"
    done = run(
        [installed, node],
        "lsp",
        "--stdio",
        cwd=sub,
        extra_env={"PWD": str(tmp_path)},
    )
    assert done.stdout == "local lsp --stdio\n"


def test_local_wrapper_copy_in_node_modules_is_skipped(tmp_path):
    bin_dir = tmp_path / "repo" / "node_modules" / ".bin"
    bin_dir.mkdir(parents=True)
    shutil.copy(WRAPPER, bin_dir / "antt")
    installed = fake(tmp_path / "installed", "antt", "installed")
    done = run([WRAPPER.parent, installed], "--version", cwd=tmp_path / "repo")
    assert done.stdout == "installed --version\n"


def test_an_installed_antt_is_used_with_the_arguments(tmp_path):
    installed = fake(tmp_path / "installed", "antt", "installed")
    fake(tmp_path / "node", "npx", "npx")
    done = run([installed, tmp_path / "node"], "check", "--allow-holes", "src/A file.antt", cwd=tmp_path)
    assert done.stdout == "installed check --allow-holes src/A file.antt\n"


def test_the_wrapper_does_not_call_itself(tmp_path):
    installed = fake(tmp_path / "installed", "antt", "installed")
    done = run([WRAPPER.parent, installed], "--version", cwd=tmp_path)
    assert done.stdout == "installed --version\n"
    # Also when PATH reaches the wrapper's folder through a link.
    link = tmp_path / "link"
    link.symlink_to(WRAPPER.parent)
    assert run([link, installed], "--version", cwd=tmp_path).stdout == "installed --version\n"


def test_another_copy_of_the_wrapper_is_skipped(tmp_path):
    # Two versions of the plugin on one PATH: each took the other for an installed antt, for ever.
    other = tmp_path / "other"
    other.mkdir()
    shutil.copy(WRAPPER, other / "antt")
    node = fake(tmp_path / "node", "npx", "npx")
    assert run([WRAPPER.parent, other, node], "--version", cwd=tmp_path).stdout == "npx -y @zeroae/antt --version\n"
    installed = fake(tmp_path / "installed", "antt", "installed")
    assert run([other, WRAPPER.parent, installed], "--version", cwd=tmp_path).stdout == "installed --version\n"


def test_without_antt_the_npm_package_is_run_through_npx(tmp_path):
    node = fake(tmp_path / "node", "npx", "npx")
    done = run([WRAPPER.parent, node], "lsp", "--stdio", cwd=tmp_path)
    assert done.stdout == "npx -y @zeroae/antt lsp --stdio\n"


def test_without_antt_or_npx_it_says_what_to_install(tmp_path):
    done = run([WRAPPER.parent], "check", "src", cwd=tmp_path)
    assert done.returncode == 127
    assert "npm install -g @zeroae/antt" in done.stderr
