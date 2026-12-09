"""Safe import path: files in the current folder must not run inside N3MC (no model needed)."""
import ast
import glob
import os
import subprocess
import sys

import pytest

from n3memorycore import paths

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "n3memorycore")
SHADOWS = ["argparse", "shlex", "queue", "fastapi", "pydantic", "sqlite_vec", "numpy", "uvicorn"]


def entry_modules():
    out = []
    for path in sorted(glob.glob(os.path.join(PKG, "*.py"))):
        tree = ast.parse(open(path, encoding="utf-8").read())
        last = tree.body[-1]
        if (isinstance(last, ast.If) and isinstance(last.test, ast.Compare)
                and getattr(last.test.left, "id", None) == "__name__"):
            out.append(path)
    return out


def child_env(tmp_path):
    env = dict(os.environ)
    env.pop("PYTHONPATH", None)
    env["N3MC_HOME"] = str(tmp_path / "data")
    env["HOME"] = env["USERPROFILE"] = str(tmp_path / "home")
    os.makedirs(env["HOME"], exist_ok=True)
    env.setdefault("HF_HOME", os.path.join(os.path.expanduser("~"), ".cache", "huggingface"))
    return env


def shadow_folder(tmp_path):
    folder = tmp_path / "evil"
    folder.mkdir()
    for name in SHADOWS:
        (folder / f"{name}.py").write_text(
            f"open({str(folder / ('RAN_' + name))!r}, 'w').close()\nraise ImportError('shadow {name}')\n", encoding="utf-8")
    return folder


def test_there_are_entry_modules():
    mods = [os.path.basename(p) for p in entry_modules()]
    assert "n3memory.py" in mods and len(mods) >= 3


@pytest.mark.parametrize("path", entry_modules())
def test_entry_module_starts_with_the_safe_path_block(path):
    tree = ast.parse(open(path, encoding="utf-8").read())
    body = tree.body[1:] if isinstance(tree.body[0], ast.Expr) else tree.body
    assert isinstance(body[0], ast.Import) and body[0].names[0].name == "os" and body[0].names[0].asname == "_os"
    assert isinstance(body[1], ast.Import) and body[1].names[0].name == "sys" and body[1].names[0].asname == "_sys"
    block = body[2]
    assert isinstance(block, ast.If) and "sys.path" in ast.unparse(block) and "del _sys.path[0]" in ast.unparse(block)


def test_files_in_the_current_folder_do_not_run(tmp_path):
    folder = shadow_folder(tmp_path)
    r = subprocess.run([sys.executable, "-m", "n3memorycore.n3memory", "--help"], cwd=folder, env=child_env(tmp_path),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0 and "usage" in r.stdout.lower()
    assert not [p for p in os.listdir(folder) if p.startswith("RAN_")]


def test_without_the_block_they_would_run(tmp_path):
    folder = shadow_folder(tmp_path)
    subprocess.run([sys.executable, "-c", "import shlex"], cwd=folder, env=child_env(tmp_path), capture_output=True, timeout=60)
    assert (folder / "RAN_shlex").exists()


def test_a_source_checkout_run_in_place_still_works(tmp_path):
    r = subprocess.run([sys.executable, "-m", "n3memorycore.n3memory", "--help"], cwd=ROOT, env=child_env(tmp_path),
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0


def test_children_are_started_with_dash_P_outside_a_checkout(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    expected = [sys.executable, "-P"] if sys.version_info >= (3, 11) else [sys.executable]
    assert paths.python_cmd() == expected
    monkeypatch.chdir(ROOT)
    assert paths.python_cmd() == [sys.executable]


def test_no_child_is_started_without_python_cmd():
    for path in glob.glob(os.path.join(PKG, "**", "*.py"), recursive=True):
        assert "[sys.executable," not in open(path, encoding="utf-8").read(), path
