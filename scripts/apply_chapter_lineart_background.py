from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu


CHAPTER_PREFIXES = tuple(f"{index} " for index in range(1, 10))


def _append_text(parent, tag: str, text: str) -> None:
    node = OxmlElement(tag)
    node.text = str(text)
    parent.append(node)


def _inline_to_page_background(inline, width: int, height: int) -> None:
    """Convert an inline picture to a full-page, behind-text anchor."""
    anchor = OxmlElement("wp:anchor")
    for key, value in {
        "distT": "0",
        "distB": "0",
        "distL": "0",
        "distR": "0",
        "simplePos": "0",
        "relativeHeight": "0",
        "behindDoc": "1",
        "locked": "1",
        "layoutInCell": "1",
        "allowOverlap": "1",
    }.items():
        anchor.set(key, value)

    simple_pos = OxmlElement("wp:simplePos")
    simple_pos.set("x", "0")
    simple_pos.set("y", "0")
    anchor.append(simple_pos)

    position_h = OxmlElement("wp:positionH")
    position_h.set("relativeFrom", "page")
    _append_text(position_h, "wp:posOffset", "0")
    anchor.append(position_h)

    position_v = OxmlElement("wp:positionV")
    position_v.set("relativeFrom", "page")
    _append_text(position_v, "wp:posOffset", "0")
    anchor.append(position_v)

    extent = OxmlElement("wp:extent")
    extent.set("cx", str(width))
    extent.set("cy", str(height))
    anchor.append(extent)

    effect_extent = OxmlElement("wp:effectExtent")
    for side in ("l", "t", "r", "b"):
        effect_extent.set(side, "0")
    anchor.append(effect_extent)
    anchor.append(OxmlElement("wp:wrapNone"))

    doc_pr = deepcopy(inline.find(qn("wp:docPr")))
    doc_pr.set("name", "Chapter orchard line-art background")
    doc_pr.set(
        "descr",
        "Decorative smart-orchard line drawing used only on chapter-opening pages",
    )
    anchor.append(doc_pr)
    anchor.append(deepcopy(inline.find(qn("wp:cNvGraphicFramePr"))))
    anchor.append(deepcopy(inline.find(qn("a:graphic"))))
    inline.getparent().replace(inline, anchor)


def _is_chapter_title(text: str) -> bool:
    normalized = " ".join(text.split())
    return any(normalized.startswith(prefix) for prefix in CHAPTER_PREFIXES)


def apply_chapter_background(source: Path, output: Path, image_path: Path) -> list[str]:
    document = Document(source)
    if not document.sections:
        raise RuntimeError("Document contains no sections")

    page_width = int(document.sections[0].page_width)
    page_height = int(document.sections[0].page_height)
    updated: list[str] = []

    for paragraph in document.paragraphs:
        title = paragraph.text.strip()
        if not _is_chapter_title(title):
            continue
        run = paragraph.add_run()
        picture = run.add_picture(
            str(image_path), width=Emu(page_width), height=Emu(page_height)
        )
        _inline_to_page_background(picture._inline, page_width, page_height)
        updated.append(title)

    if len(updated) != 9:
        raise RuntimeError(
            f"Expected 9 chapter titles, found {len(updated)}: {updated!r}"
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)
    return updated


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--image", required=True, type=Path)
    args = parser.parse_args()
    for title in apply_chapter_background(args.source, args.output, args.image):
        print(title)


if __name__ == "__main__":
    main()
