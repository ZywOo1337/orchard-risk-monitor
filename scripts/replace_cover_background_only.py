from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Pt


def clear_header(header) -> None:
    element = header._element
    for child in list(element):
        element.remove(child)
    element.append(OxmlElement("w:p"))


def append_text(parent, tag: str, text: str) -> None:
    node = OxmlElement(tag)
    node.text = str(text)
    parent.append(node)


def inline_to_background(inline, width: int, height: int) -> None:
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
    append_text(position_h, "wp:posOffset", "0")
    anchor.append(position_h)

    position_v = OxmlElement("wp:positionV")
    position_v.set("relativeFrom", "page")
    append_text(position_v, "wp:posOffset", "0")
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
    doc_pr.set("name", "Cover background")
    doc_pr.set("descr", "Fifty-percent smart-orchard line-art cover background")
    anchor.append(doc_pr)
    anchor.append(deepcopy(inline.find(qn("wp:cNvGraphicFramePr"))))
    anchor.append(deepcopy(inline.find(qn("a:graphic"))))
    inline.getparent().replace(inline, anchor)


def replace_cover(source: Path, output: Path, cover_image: Path) -> None:
    document = Document(source)
    section = document.sections[0]
    section.different_first_page_header_footer = True
    section.first_page_header.is_linked_to_previous = False
    clear_header(section.first_page_header)

    paragraph = section.first_page_header.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1
    run = paragraph.add_run()
    width = int(section.page_width)
    height = int(section.page_height)
    picture = run.add_picture(str(cover_image), width=Emu(width), height=Emu(height))
    inline_to_background(picture._inline, width, height)

    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cover-image", required=True, type=Path)
    args = parser.parse_args()
    replace_cover(args.source, args.output, args.cover_image)


if __name__ == "__main__":
    main()
