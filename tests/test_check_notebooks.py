"""The notebook checker must pass on the repo and catch the mistakes people really make."""

import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_notebooks import run  # noqa: E402


def test_repo_items_are_valid():
    report = run(ROOT)
    assert report.errors == [], "\n".join(report.errors)


@pytest.fixture
def repo_copy(tmp_path):
    """A throwaway copy of the item folders to break on purpose."""
    for item in ROOT.iterdir():
        if item.is_dir() and (item / ".platform").exists():
            shutil.copytree(item, tmp_path / item.name)
    return tmp_path


def notebook(repo_copy):
    return next(repo_copy.glob("*.Notebook")) / "notebook-content.py"


def test_damaged_cell_marker_is_caught(repo_copy):
    nb = notebook(repo_copy)
    nb.write_text(nb.read_text(encoding="utf-8").replace("# CELL ********************", "# CELL *****", 1), encoding="utf-8")
    assert any("asterisks" in e for e in run(repo_copy).errors)


def test_broken_meta_json_is_caught(repo_copy):
    nb = notebook(repo_copy)
    nb.write_text(nb.read_text(encoding="utf-8").replace("# META {", "# META {{", 1), encoding="utf-8")
    assert any("not valid JSON" in e for e in run(repo_copy).errors)


def test_python_syntax_error_is_caught(repo_copy):
    nb = notebook(repo_copy)
    nb.write_text(nb.read_text(encoding="utf-8") + "\n# CELL ********************\n\nprint('oops'\n", encoding="utf-8")
    assert any("syntax error" in e for e in run(repo_copy).errors)


def test_copied_folder_with_same_logical_id_is_caught(repo_copy):
    src = next(repo_copy.glob("*.Notebook"))
    shutil.copytree(src, repo_copy / "Copy_Of_Notebook.Notebook")
    pf = repo_copy / "Copy_Of_Notebook.Notebook" / ".platform"
    data = json.loads(pf.read_text(encoding="utf-8"))
    data["metadata"]["displayName"] = "Copy_Of_Notebook"
    pf.write_text(json.dumps(data), encoding="utf-8")
    assert any("logicalId is the same" in e for e in run(repo_copy).errors)


def test_missing_platform_file_is_caught(repo_copy):
    (next(repo_copy.glob("*.Notebook")) / ".platform").unlink()
    assert any("missing .platform" in e for e in run(repo_copy).errors)


def test_wrong_item_type_is_caught(repo_copy):
    pf = next(repo_copy.glob("*.Notebook")) / ".platform"
    data = json.loads(pf.read_text(encoding="utf-8"))
    data["metadata"]["type"] = "Lakehouse"
    pf.write_text(json.dumps(data), encoding="utf-8")
    assert any("folder name ends in" in e for e in run(repo_copy).errors)
