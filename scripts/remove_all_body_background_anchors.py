from __future__ import annotations

import argparse
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn


def remove_all_body_backgrounds(source: Path, output: Path) -> int:
    document = Document(source)
    removed = 0

    for paragraph in document.paragraphs:
        for run in list(paragraph._p.findall(qn("w:r"))):
            if any(True for _ in run.iter(qn("wp:anchor"))):
                paragraph._p.remove(run)
                removed += 1

    if removed == 0:
        raise RuntimeError("No body background anchors were found")

    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)
    return removed


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(remove_all_body_backgrounds(args.source, args.output))


if __name__ == "__main__":
    main()
