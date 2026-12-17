"""Load the '# @testable' cells of a Fabric notebook so pytest can test them locally.

A testable cell holds only imports and function definitions: no spark.read,
no writes. Mark it by starting the cell with a '# @testable' comment.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from check_notebooks import parse_notebook  # noqa: E402


def load_testable(notebook_folder: str) -> SimpleNamespace:
    """Run every '# @testable' cell of <notebook_folder>/notebook-content.py and return its names."""
    path = ROOT / notebook_folder / "notebook-content.py"
    cells, problems = parse_notebook(path.read_text(encoding="utf-8-sig"))
    if problems:
        raise ValueError(f"{path} is damaged: {problems}")
    namespace: dict = {"__name__": f"fabric_notebook_{path.parent.stem}"}
    found = 0
    for cell in cells:
        first = next((ln for ln in cell.lines if ln.strip()), "")
        if cell.kind == "CELL" and first.startswith("# @testable"):
            exec(compile(cell.source, f"{path}:cell@{cell.start_line}", "exec"), namespace)
            found += 1
    if not found:
        raise ValueError(f"no '# @testable' cell in {path}")
    return SimpleNamespace(**{k: v for k, v in namespace.items() if not k.startswith("__")})
