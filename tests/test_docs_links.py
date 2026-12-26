"""Repository documentation relative-link check with a documented vendor exclusion."""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"```.*?```", re.S)
SKIP_PREFIXES = ("http://", "https://", "mailto:", "#", "/", "data:", "tel:")


def _markdown_files():
    files = []
    for path in sorted(ROOT.rglob("*.md")):
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith((".git/", "vendor/")):
            continue
        files.append(path)
    return files


def test_vendor_readmes_are_documented_as_excluded():
    notice = (ROOT / "vendor" / "README.md").read_text(encoding="utf-8")
    assert "exclude" in notice.lower()
    assert (ROOT / "vendor" / "bond-api" / "README.md").is_file()


def test_project_markdown_relative_links_resolve():
    files = _markdown_files()
    assert len(files) > 5
    broken = []
    for path in files:
        text = FENCE.sub("", path.read_text(encoding="utf-8", errors="ignore"))
        for match in LINK.finditer(text):
            target = match.group(1).split("#", 1)[0]
            if (
                not target
                or target.startswith(SKIP_PREFIXES)
                or "{{" in target
                or "<" in target
            ):
                continue
            candidate = (path.parent / unquote(target)).resolve()
            if not candidate.exists():
                broken.append(f"{path.relative_to(ROOT)}: {match.group(1)}")
    assert not broken, "\n".join(broken)
