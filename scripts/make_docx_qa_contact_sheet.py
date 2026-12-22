"""将文档渲染页拼成QA缩略总览，仅用于本地视觉检查。"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw


def main(source: str, output: str, columns: int = 5, thumb_width: int = 210) -> None:
    files = sorted(Path(source).glob("page-*.png"))
    if not files:
        raise FileNotFoundError(source)
    with Image.open(files[0]) as sample:
        ratio = sample.height / sample.width
    thumb_height = int(thumb_width * ratio)
    label_height = 24
    gap = 12
    rows = math.ceil(len(files) / columns)
    sheet = Image.new("RGB", (columns * (thumb_width + gap) + gap, rows * (thumb_height + label_height + gap) + gap), "#D7DEE4")
    draw = ImageDraw.Draw(sheet)
    for index, path in enumerate(files):
        x = gap + (index % columns) * (thumb_width + gap)
        y = gap + (index // columns) * (thumb_height + label_height + gap)
        with Image.open(path) as image:
            thumb = image.convert("RGB").resize((thumb_width, thumb_height))
        sheet.paste(thumb, (x, y + label_height))
        draw.text((x + 4, y + 3), f"page {index + 1}", fill="#102A43")
    Path(output).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=92)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
