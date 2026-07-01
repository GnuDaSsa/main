from __future__ import annotations

import argparse
import base64
import mimetypes
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Final


IMG_SRC_PATTERN: Final[re.Pattern[str]] = re.compile(r'(<img\b[^>]*\bsrc=")([^":#?][^"]*)(")', re.IGNORECASE)


def data_url(path: Path) -> str:
    mime_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def embed_images(html_path: Path, output_path: Path) -> None:
    html_text = html_path.read_text(encoding="utf-8")
    base_dir = html_path.parent

    def replace(match: re.Match[str]) -> str:
        prefix, source, suffix = match.groups()
        image_path = (base_dir / source).resolve()
        if not image_path.is_file():
            return match.group(0)
        return prefix + data_url(image_path) + suffix

    output_path.write_text(IMG_SRC_PATTERN.sub(replace, html_text), encoding="utf-8")


def default_output_path(html_path: Path) -> Path:
    return html_path.with_name(html_path.stem + "_단일파일" + html_path.suffix)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("html", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args(argv)
    html_path = args.html.resolve()
    output_path = (args.output or default_output_path(html_path)).resolve()
    embed_images(html_path, output_path)
    print(output_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
