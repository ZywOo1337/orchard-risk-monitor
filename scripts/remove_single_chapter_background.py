from __future__ import annotations

import argparse
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


def remove_background(source: Path, output: Path, title: str) -> int:
    document = Document(source)
    matches = [p for p in document.paragraphs if p.text.strip() == title]
    if len(matches) != 1:
        raise RuntimeError(f"Expected one paragraph titled {title!r}, found {len(matches)}")

    paragraph = matches[0]
    removed = 0
    for run in list(paragraph._p.findall(qn("w:r"))):
        if any(True for _ in run.iter(qn("wp:anchor"))):
            paragraph._p.remove(run)
            removed += 1

    if removed != 1:
        raise RuntimeError(f"Expected one background anchor, removed {removed}")

    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)
    return removed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--title", required=True)
    args = parser.parse_args()
    print(remove_background(args.source, args.output, args.title))


if __name__ == "__main__":
    main()
