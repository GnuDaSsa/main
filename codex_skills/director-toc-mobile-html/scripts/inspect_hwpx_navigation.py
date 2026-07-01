from __future__ import annotations

import argparse
import json
import re
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Final


SECTION_PATTERN: Final[re.Pattern[str]] = re.compile(r"^Contents/section\d+\.xml$")
TEXT_PATTERN: Final[re.Pattern[str]] = re.compile(r"<hp:t(?:\s[^>]*)?>(.*?)</hp:t>|<hp:t\s*/>", re.DOTALL)
CHAR_PR_PATTERN: Final[re.Pattern[str]] = re.compile(r"<hh:charPr\b[^>]*\bid=\"([^\"]+)\"[^>]*>", re.DOTALL)
BOOKMARK_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"<hp:bookmark\b[^>]*\bname=\"([^\"]+)\"|"
    r"<hp:fieldBegin\b[^>]*\btype=\"BOOKMARK\"[^>]*\bname=\"([^\"]+)\"",
    re.DOTALL,
)
HYPERLINK_PATTERN: Final[re.Pattern[str]] = re.compile(r"<hp:fieldBegin\b[^>]*\btype=\"HYPERLINK\"", re.DOTALL)


@dataclass(frozen=True, slots=True)
class SectionReport:
    name: str
    bytes: int
    bookmarks: int
    hyperlinks: int
    toc_like_rows: int


@dataclass(frozen=True, slots=True)
class NavigationReport:
    path: str
    sections: list[SectionReport]
    total_bookmarks: int
    total_hyperlinks: int
    highlight_char_pr_ids: list[str]
    bookmark_names: list[str]


def clean_xml_text(value: str) -> str:
    return (
        value.replace("&lt;", "<")
        .replace("&gt;", ">")
        .replace("&amp;", "&")
        .replace("&quot;", '"')
        .replace("&apos;", "'")
    )


def text_lines(section_xml: str) -> list[str]:
    chunks: list[str] = []
    for match in TEXT_PATTERN.finditer(section_xml):
        if match.group(1) is None:
            chunks.append("")
        else:
            chunks.append(clean_xml_text(match.group(1)))
    return [line.strip() for line in "".join(chunks).splitlines() if line.strip()]


def count_toc_like_rows(section_xml: str) -> int:
    count = 0
    for line in text_lines(section_xml):
        if re.search(r"[-ㆍ·\.]{3,}\s*\d{1,3}$", line) or re.search(r"\s{3,}\d{1,3}$", line):
            count += 1
    return count


def read_text(zf: zipfile.ZipFile, name: str) -> str:
    return zf.read(name).decode("utf-8", errors="replace")


def highlight_char_pr_ids(header_xml: str) -> list[str]:
    ids: list[str] = []
    for match in CHAR_PR_PATTERN.finditer(header_xml):
        tag = match.group(0)
        if 'shadeColor="none"' not in tag and "shadeColor=" in tag:
            ids.append(match.group(1))
    return ids


def extract_bookmark_names(section_xml: str) -> list[str]:
    names: list[str] = []
    for match in BOOKMARK_PATTERN.finditer(section_xml):
        names.append(match.group(1) or match.group(2))
    return names


def inspect(path: Path) -> NavigationReport:
    if not zipfile.is_zipfile(path):
        raise ValueError(f"Not a ZIP-based HWPX file: {path}")

    with zipfile.ZipFile(path) as zf:
        names = zf.namelist()
        section_names = [name for name in names if SECTION_PATTERN.match(name)]
        header_xml = read_text(zf, "Contents/header.xml") if "Contents/header.xml" in names else ""

        sections: list[SectionReport] = []
        bookmark_names: list[str] = []
        for name in section_names:
            xml = read_text(zf, name)
            section_bookmark_names = extract_bookmark_names(xml)
            bookmark_names.extend(section_bookmark_names)
            sections.append(
                SectionReport(
                    name=name,
                    bytes=len(xml.encode("utf-8")),
                    bookmarks=len(section_bookmark_names),
                    hyperlinks=len(HYPERLINK_PATTERN.findall(xml)),
                    toc_like_rows=count_toc_like_rows(xml),
                )
            )

    return NavigationReport(
        path=str(path),
        sections=sections,
        total_bookmarks=sum(section.bookmarks for section in sections),
        total_hyperlinks=sum(section.hyperlinks for section in sections),
        highlight_char_pr_ids=highlight_char_pr_ids(header_xml),
        bookmark_names=bookmark_names,
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("hwpx", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    try:
        report = inspect(args.hwpx.resolve())
    except ValueError as exc:
        print(f"error: {exc}")
        print("hint: normalize with normalize_to_hwpx.py before XML bookmark work.")
        return 2
    if args.json:
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
        return 0

    print(f"path: {report.path}")
    print(f"bookmarks: {report.total_bookmarks}")
    print(f"hyperlinks: {report.total_hyperlinks}")
    print("highlight_char_pr_ids: " + ", ".join(report.highlight_char_pr_ids))
    print("sections:")
    for section in report.sections:
        print(
            f"  {section.name}: bookmarks={section.bookmarks}, "
            f"hyperlinks={section.hyperlinks}, toc_like_rows={section.toc_like_rows}"
        )
    if report.bookmark_names:
        print("bookmark_names:")
        for name in report.bookmark_names[:50]:
            print(f"  - {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
