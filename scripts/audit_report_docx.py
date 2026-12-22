from __future__ import annotations

import argparse
import hashlib
import json
import re
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn
from docx.table import Table
from docx.text.paragraph import Paragraph


FIG_CAPTION_RE = re.compile(r"^\s*图\s*([0-9一二三四五六七八九十]+)\s*[\.．、　:]?\s*(.*)$")
TABLE_CAPTION_RE = re.compile(r"^\s*表\s*([0-9一二三四五六七八九十]+)\s*[\.．、　:]?\s*(.*)$")
EQUATION_NO_RE = re.compile(r"[（(]\s*(\d+)\s*[）)]\s*$")
REFERENCE_RE = re.compile(r"(?:见|如|由|根据|参见|结合)?\s*([图表])\s*([0-9一二三四五六七八九十]+)")


def iter_blocks(parent):
    if hasattr(parent, "element"):
        parent_elm = parent.element.body
    else:
        parent_elm = parent._tc
    for child in parent_elm.iterchildren():
        if child.tag == qn("w:p"):
            yield Paragraph(child, parent)
        elif child.tag == qn("w:tbl"):
            yield Table(child, parent)


def para_text(p: Paragraph) -> str:
    return "".join(p._p.itertext()).strip()


def table_text(tbl: Table) -> list[list[str]]:
    return [[" ".join(c.text.split()) for c in row.cells] for row in tbl.rows]


def sha1_text(value: str) -> str:
    return hashlib.sha1(value.encode("utf-8")).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("docx")
    parser.add_argument("--out")
    args = parser.parse_args()
    path = Path(args.docx)
    doc = Document(path)

    report: dict = {
        "path": str(path),
        "paragraphs": [],
        "tables": [],
        "headings": [],
        "figure_captions": [],
        "table_captions": [],
        "equation_candidates": [],
        "references": [],
        "block_order": [],
        "duplicate_table_groups": {},
        "media": [],
        "image_occurrences": [],
        "font_stats": {},
    }

    table_hashes = defaultdict(list)
    table_size_counter = Counter()
    table_font_counter = Counter()
    p_index = 0
    t_index = 0
    for block_index, block in enumerate(iter_blocks(doc)):
        if isinstance(block, Paragraph):
            text = para_text(block)
            drawings = len(block._p.xpath(".//w:drawing")) + len(block._p.xpath(".//w:pict"))
            maths = len(block._p.xpath(".//m:oMath")) + len(block._p.xpath(".//m:oMathPara"))
            instr = [node.text or "" for node in block._p.xpath(".//w:instrText")]
            item = {
                "index": p_index,
                "block_index": block_index,
                "style": block.style.name if block.style else "",
                "text": text,
                "drawings": drawings,
                "maths": maths,
                "fields": instr,
                "alignment": str(block.alignment),
            }
            report["paragraphs"].append(item)
            report["block_order"].append({"type": "p", **item})
            if block.style and (block.style.name.startswith("Heading") or "标题" in block.style.name):
                report["headings"].append(item)
            m = FIG_CAPTION_RE.match(text)
            if m:
                report["figure_captions"].append({**item, "number": m.group(1), "caption": m.group(2)})
            m = TABLE_CAPTION_RE.match(text)
            if m:
                report["table_captions"].append({**item, "number": m.group(1), "caption": m.group(2)})
            if maths or EQUATION_NO_RE.search(text) or any(ch in text for ch in ("=", "∑", "Σ", "P(", "logit", "sigmoid")):
                if len(text) <= 260:
                    report["equation_candidates"].append(item)
            for match in REFERENCE_RE.finditer(text):
                report["references"].append({"paragraph_index": p_index, "kind": match.group(1), "number": match.group(2), "context": text})
            for blip in block._p.xpath(".//a:blip"):
                rid = blip.get(qn("r:embed"))
                report["image_occurrences"].append({"paragraph_index": p_index, "block_index": block_index, "rid": rid, "text": text})
            p_index += 1
        else:
            matrix = table_text(block)
            normalized = "\n".join("\t".join(row) for row in matrix)
            h = sha1_text(normalized)
            table_hashes[h].append(t_index)
            size = [len(matrix), max((len(r) for r in matrix), default=0)]
            item = {
                "index": t_index,
                "block_index": block_index,
                "rows": size[0],
                "cols": size[1],
                "first_rows": matrix[:3],
                "hash": h,
            }
            report["tables"].append(item)
            report["block_order"].append({"type": "table", **item})
            for row in block.rows:
                for cell in row.cells:
                    for p in cell.paragraphs:
                        for run in p.runs:
                            if run.text.strip():
                                pts = round(run.font.size.pt, 2) if run.font.size else None
                                table_size_counter[str(pts)] += len(run.text.strip())
                                name = run.font.name or ""
                                east = ""
                                rpr = run._element.rPr
                                if rpr is not None and rpr.rFonts is not None:
                                    east = rpr.rFonts.get(qn("w:eastAsia")) or ""
                                table_font_counter[f"{name}|{east}"] += len(run.text.strip())
            t_index += 1

    report["duplicate_table_groups"] = {h: idx for h, idx in table_hashes.items() if len(idx) > 1}
    report["font_stats"] = {"table_sizes_weighted_chars": table_size_counter, "table_fonts_weighted_chars": table_font_counter}

    rel_map = {rid: str(rel.target_ref) for rid, rel in doc.part.rels.items()}
    for occ in report["image_occurrences"]:
        occ["target"] = rel_map.get(occ["rid"], "")

    with zipfile.ZipFile(path) as zf:
        for name in sorted(n for n in zf.namelist() if n.startswith("word/media/")):
            data = zf.read(name)
            report["media"].append({"name": name, "size": len(data), "sha1": hashlib.sha1(data).hexdigest()})

    output = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(output, encoding="utf-8")
    else:
        print(output)


if __name__ == "__main__":
    main()
