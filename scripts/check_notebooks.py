"""Check that Fabric item folders in this repo are still valid before you push.

Usage:
    python scripts/check_notebooks.py            # check the repo you are in
    python scripts/check_notebooks.py <folder>   # check another folder

Exit code 0 = all good, 1 = at least one error. Warnings never fail the run.
Uses only the Python standard library, so it runs anywhere.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

FIRST_LINE = "# Fabric notebook source"
MARKER_RE = re.compile(r"^# (METADATA|CELL|MARKDOWN|PARAMETERS CELL) (\*+)$")
NEAR_MARKER_RE = re.compile(r"^#\s*(METADATA|CELL|MARKDOWN|PARAMETERS CELL)\b(?!\s*\*{20}$)")
GUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", ".pytest_cache", ".ruff_cache"}
STARS = 20


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def error(self, where: Path | str, msg: str) -> None:
        self.errors.append(f"ERROR   {where}: {msg}")

    def warn(self, where: Path | str, msg: str) -> None:
        self.warnings.append(f"WARNING {where}: {msg}")


@dataclass
class Cell:
    kind: str  # "CELL", "MARKDOWN", "PARAMETERS CELL"
    start_line: int
    lines: list[str]
    meta: dict | None = None

    @property
    def source(self) -> str:
        return "\n".join(self.lines)


def parse_notebook(text: str) -> tuple[list[Cell], list[tuple[int, str]]]:
    """Split notebook-content.py into cells. Returns (cells, problems)."""
    problems: list[tuple[int, str]] = []
    lines = text.splitlines()
    cells: list[Cell] = []
    current: Cell | None = None
    meta_lines: list[str] | None = None
    meta_start = 0

    def close_meta() -> None:
        nonlocal meta_lines
        if meta_lines is None:
            return
        raw = "\n".join(meta_lines).strip()
        if not raw:
            problems.append((meta_start, "METADATA block is empty"))
        else:
            try:
                data = json.loads(raw)
                if current is not None and current.meta is None:
                    current.meta = data
            except json.JSONDecodeError as exc:
                problems.append((meta_start + exc.lineno, f"META block is not valid JSON ({exc.msg})"))
        meta_lines = None

    for i, line in enumerate(lines[1:], start=2):
        m = MARKER_RE.match(line)
        if m:
            kind, stars = m.groups()
            if len(stars) != STARS:
                problems.append((i, f"marker '# {kind}' has {len(stars)} asterisks, Fabric writes {STARS}"))
            if kind == "METADATA":
                close_meta()
                meta_lines = []
                meta_start = i
            else:
                close_meta()
                current = Cell(kind=kind, start_line=i + 1, lines=[])
                cells.append(current)
            continue
        if NEAR_MARKER_RE.match(line):
            problems.append((i, f"looks like a damaged cell marker: {line.strip()!r}"))
        if meta_lines is not None:
            if line.startswith("# META"):
                meta_lines.append(line[len("# META"):])
            elif line.strip() == "":
                continue
            else:
                problems.append((i, "unexpected line inside a METADATA block (every line must start with '# META')"))
            continue
        if current is not None:
            current.lines.append(line)
    close_meta()
    return cells, problems


def check_notebook(folder: Path, report: Report, lakehouses: set[str]) -> None:
    nb = folder / "notebook-content.py"
    if not nb.exists():
        ipynb = folder / "notebook-content.ipynb"
        if ipynb.exists():
            report.warn(folder, "stored as .ipynb; only .platform is checked")
        else:
            report.error(folder, "missing notebook-content.py")
        return
    text = nb.read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if not lines or lines[0].strip() != FIRST_LINE:
        report.error(nb, f"line 1 must be '{FIRST_LINE}'")
        return
    cells, problems = parse_notebook(text)
    for line_no, msg in problems:
        report.error(f"{nb}:{line_no}", msg)
    code_cells = [c for c in cells if c.kind in ("CELL", "PARAMETERS CELL")]
    if not code_cells:
        report.error(nb, "no '# CELL' markers found")
    for cell in code_cells:
        if any(ln.startswith("# MAGIC") for ln in cell.lines):
            continue  # magic cells (%%sql, %pip...) are not plain Python
        lang = (cell.meta or {}).get("language", "python")
        if lang != "python":
            continue
        try:
            ast.parse(cell.source)
        except SyntaxError as exc:
            report.error(f"{nb}:{cell.start_line + (exc.lineno or 1) - 1}", f"Python syntax error: {exc.msg}")
    # Default lakehouse should exist in this repo (warning only: it can live in another workspace).
    for m in re.finditer(r'"default_lakehouse_name":\s*"([^"]+)"', text):
        if lakehouses and m.group(1) not in lakehouses:
            report.warn(nb, f"default lakehouse '{m.group(1)}' is not an item in this repo")


def check_platform(folder: Path, report: Report, ids: dict[str, Path]) -> None:
    pf = folder / ".platform"
    if not pf.exists():
        report.error(folder, "missing .platform file (Fabric cannot match this folder to an item)")
        return
    try:
        data = json.loads(pf.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as exc:
        report.error(pf, f"not valid JSON ({exc.msg}, line {exc.lineno})")
        return
    meta = data.get("metadata", {})
    cfg = data.get("config", {})
    item_type = meta.get("type")
    suffix = folder.name.rsplit(".", 1)[-1] if "." in folder.name else ""
    if item_type != suffix:
        report.error(pf, f"type is '{item_type}' but the folder name ends in '.{suffix}'")
    if not meta.get("displayName"):
        report.error(pf, "displayName is empty")
    elif folder.name != f"{meta['displayName']}.{suffix}":
        report.warn(pf, f"displayName '{meta['displayName']}' differs from the folder name (fine after a rename in Fabric)")
    lid = cfg.get("logicalId", "")
    if not GUID_RE.match(lid):
        report.error(pf, f"logicalId '{lid}' is not a valid GUID")
    elif lid.lower() in ids:
        report.error(pf, f"logicalId is the same as in {ids[lid.lower()]} (copied folder? each item needs its own)")
    else:
        ids[lid.lower()] = folder


def find_item_folders(root: Path) -> list[Path]:
    found = []
    for p in sorted(root.rglob("*")):
        if not p.is_dir() or any(part in SKIP_DIRS for part in p.relative_to(root).parts):
            continue
        looks_like_item = re.match(r".+\.[A-Z][A-Za-z]+$", p.name) is not None
        if (p / ".platform").exists() or looks_like_item:
            found.append(p)
    return found


def run(root: Path) -> Report:
    report = Report()
    items = find_item_folders(root)
    if not items:
        report.error(root, "no Fabric item folders found")
        return report
    lakehouses = {p.name.rsplit(".", 1)[0] for p in items if p.name.endswith(".Lakehouse")}
    ids: dict[str, Path] = {}
    for folder in items:
        rel = folder.relative_to(root)
        check_platform(folder, report, ids)
        if folder.name.endswith(".Notebook"):
            check_notebook(folder, report, lakehouses)
        report.__dict__.setdefault("checked", []).append(str(rel))
    return report


def main(argv: list[str]) -> int:
    root = Path(argv[1]) if len(argv) > 1 else Path.cwd()
    report = run(root.resolve())
    for line in report.warnings + report.errors:
        print(line)
    checked = report.__dict__.get("checked", [])
    status = "FAILED" if report.errors else "OK"
    print(f"\n{status}: {len(checked)} item(s) checked, {len(report.errors)} error(s), {len(report.warnings)} warning(s)")
    return 1 if report.errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
