"""The issue index: every issue once, links that fit their numbers, and counts that add up."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGE = (ROOT / "docs/ROADMAP_AND_ISSUES.md").read_text(encoding="utf-8")
ISSUES = "https://github.com/mickdarling/technostaff/issues/"
PULL_REQUESTS = {7, 8}  # GitHub numbers both in one row


def rows(section: str) -> list[int]:
    return [int(n) for n in re.findall(r"^\| \[#(\d+)\]", section, re.M)]


def test_every_issue_is_listed_once():
    listed = rows(PAGE)
    assert len(listed) == len(set(listed))
    assert set(listed) | PULL_REQUESTS == set(range(1, max(listed) + 1))


def test_each_link_goes_to_its_own_number():
    links = re.findall(r"\[#(\d+)\]\((\S+?)\)", PAGE)
    assert links and all(url == ISSUES + n for n, url in links)


def test_the_summary_counts_its_sections():
    parts = re.split(r"^## (?=\d )", PAGE, flags=re.M)[1:]
    counts = {part.split("\n")[0]: len(rows(part)) for part in parts}
    summary = dict(re.findall(r"^\| \[(\d [^\]]+)\]\(#[^)]+\) \| (\d+) \|", PAGE, re.M))
    assert {name: int(n) for name, n in summary.items()} == counts


def test_issues_named_in_other_pages_are_in_the_index():
    known = set(rows(PAGE)) | PULL_REQUESTS
    for page in [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md"), *(ROOT / "procurement").glob("*.md")]:
        for n in re.findall(re.escape(ISSUES) + r"(\d+)", page.read_text(encoding="utf-8")):
            assert int(n) in known, f"{page.name}: #{n}"
