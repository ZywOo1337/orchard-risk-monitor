from __future__ import annotations

import argparse
from copy import deepcopy
from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Pt


def _clear_header(header) -> None:
    """Remove existing header content while keeping one usable paragraph."""
    element = header._element
    for child in list(element):
        element.remove(child)
    element.append(OxmlElement("w:p"))


def _append_text(parent, tag: str, text: str, **attrs) -> None:
    node = OxmlElement(tag)
    for key, value in attrs.items():
        node.set(key, str(value))
    node.text = str(text)
    parent.append(node)


def _inline_to_page_anchor(inline, x: int, y: int, width: int, height: int):
    """Convert a python-docx inline picture to a behind-text page anchor."""
    anchor = OxmlElement("wp:anchor")
    anchor.set("distT", "0")
    anchor.set("distB", "0")
    anchor.set("distL", "0")
    anchor.set("distR", "0")
    anchor.set("simplePos", "0")
    anchor.set("relativeHeight", "0")
    anchor.set("behindDoc", "1")
    anchor.set("locked", "0")
    anchor.set("layoutInCell", "1")
    anchor.set("allowOverlap", "1")

    simple_pos = OxmlElement("wp:simplePos")
    simple_pos.set("x", "0")
    simple_pos.set("y", "0")
    anchor.append(simple_pos)

    position_h = OxmlElement("wp:positionH")
    position_h.set("relativeFrom", "page")
    _append_text(position_h, "wp:posOffset", x)
    anchor.append(position_h)

    position_v = OxmlElement("wp:positionV")
    position_v.set("relativeFrom", "page")
    _append_text(position_v, "wp:posOffset", y)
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
    doc_pr.set("name", "Report background")
    doc_pr.set("descr", "Decorative academic ecology background")
    anchor.append(doc_pr)
    anchor.append(deepcopy(inline.find(qn("wp:cNvGraphicFramePr"))))
    anchor.append(deepcopy(inline.find(qn("a:graphic"))))

    inline.getparent().replace(inline, anchor)
    return anchor


def _add_page_background(header, image_path: Path, page_width: int, page_height: int) -> None:
    _clear_header(header)
    paragraph = header.paragraphs[0]
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = 1
    run = paragraph.add_run()
    shape = run.add_picture(str(image_path), width=Emu(page_width), height=Emu(page_height))
    _inline_to_page_anchor(shape._inline, 0, 0, page_width, page_height)


def _set_compatibility_flags(document: Document) -> None:
    settings = document.settings._element
    if settings.find(qn("w:displayBackgroundShape")) is None:
        settings.append(OxmlElement("w:displayBackgroundShape"))


def apply_style(source: Path, output: Path, cover_image: Path, body_image: Path) -> None:
    document = Document(source)
    if not document.sections:
        raise RuntimeError("Document contains no sections")

    first_section = document.sections[0]
    first_section.different_first_page_header_footer = True
    first_section.first_page_header.is_linked_to_previous = False
    first_section.header.is_linked_to_previous = False

    page_width = int(first_section.page_width)
    page_height = int(first_section.page_height)
    _add_page_background(first_section.first_page_header, cover_image, page_width, page_height)
    _add_page_background(first_section.header, body_image, page_width, page_height)

    # Later sections reuse the same restrained body background without creating
    # new floating objects in the document body or changing pagination.
    for section in document.sections[1:]:
        section.header.is_linked_to_previous = True

    _set_compatibility_flags(document)
    output.parent.mkdir(parents=True, exist_ok=True)
    document.save(output)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--cover-image", required=True, type=Path)
    parser.add_argument("--body-image", required=True, type=Path)
    args = parser.parse_args()
    apply_style(args.source, args.output, args.cover_image, args.body_image)


if __name__ == "__main__":
    main()
