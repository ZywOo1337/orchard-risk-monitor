"""从本地PlantVillage苹果子集生成论文用四类叶片4×4样本矩阵。"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps


ROOT = Path(__file__).resolve().parents[1]
DATASET = (
    ROOT
    / "data/external/public_datasets/PlantVillage"
    / "Plant_leaf_diseases_dataset_without_augmentation"
    / "Plant_leave_diseases_dataset_without_augmentation"
)
OUTPUT = ROOT / "results/figures/fig_apple_leaf_examples.png"
BLACK = (0, 0, 0)

ROWS = [
    (
        "健康叶片",
        [
            "Apple___healthy/image (1).JPG",
            "Apple___healthy/image (100).JPG",
            "Apple___healthy/image (258).JPG",
            "Apple___healthy/image (500).JPG",
        ],
    ),
    (
        "苹果黑星病",
        [
            "Apple___Apple_scab/image (1).JPG",
            "Apple___Apple_scab/image (100).JPG",
            "Apple___Apple_scab/image (300).JPG",
            "Apple___Apple_scab/image (600).JPG",
        ],
    ),
    (
        "苹果黑腐病",
        [
            "Apple___Black_rot/image (1).JPG",
            "Apple___Black_rot/image (100).JPG",
            "Apple___Black_rot/image (379).JPG",
            "Apple___Black_rot/image (600).JPG",
        ],
    ),
    (
        "雪松苹果锈病",
        [
            "Apple___Cedar_apple_rust/image (1).JPG",
            "Apple___Cedar_apple_rust/image (80).JPG",
            "Apple___Cedar_apple_rust/image (160).JPG",
            "Apple___Cedar_apple_rust/image (250).JPG",
        ],
    ),
]


def build() -> Path:
    panel_size = 470
    row_label_width = 230
    column_header_height = 72
    outer_margin = 38
    column_gap = 24
    row_gap = 24
    width = outer_margin * 2 + row_label_width + panel_size * 4 + column_gap * 3
    height = outer_margin * 2 + column_header_height + panel_size * 4 + row_gap * 3
    canvas = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(canvas)
    row_font = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 30)
    header_font = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 27)
    panel_font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 24)

    for column in range(4):
        text = f"样例 {column + 1}"
        box = draw.textbbox((0, 0), text, font=header_font)
        x = outer_margin + row_label_width + column * (panel_size + column_gap)
        draw.text(
            (x + (panel_size - (box[2] - box[0])) / 2, outer_margin + 12),
            text,
            fill=BLACK,
            font=header_font,
        )

    letters = "abcdefghijklmnop"
    for row, (row_label, relatives) in enumerate(ROWS):
        y = outer_margin + column_header_height + row * (panel_size + row_gap)
        label_box = draw.textbbox((0, 0), row_label, font=row_font)
        draw.text(
            (
                outer_margin + (row_label_width - (label_box[2] - label_box[0])) / 2,
                y + (panel_size - (label_box[3] - label_box[1])) / 2,
            ),
            row_label,
            fill=BLACK,
            font=row_font,
        )
        for column, relative in enumerate(relatives):
            source = DATASET / relative
            if not source.is_file():
                raise FileNotFoundError(source)
            x = outer_margin + row_label_width + column * (panel_size + column_gap)
            with Image.open(source) as original:
                image = ImageOps.fit(
                    original.convert("RGB"),
                    (panel_size, panel_size),
                    method=Image.Resampling.LANCZOS,
                )
            canvas.paste(image, (x, y))
            draw.rectangle((x, y, x + panel_size - 1, y + panel_size - 1), outline=(35, 35, 35), width=2)
            label = f"({letters[row * 4 + column]})"
            label_box = draw.textbbox((0, 0), label, font=panel_font)
            badge = (x + 10, y + 9, x + 22 + label_box[2] - label_box[0], y + 18 + label_box[3] - label_box[1])
            draw.rectangle(badge, fill=(255, 255, 255))
            draw.text((x + 16, y + 10), label, fill=BLACK, font=panel_font)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(OUTPUT, dpi=(300, 300), optimize=True)
    return OUTPUT


if __name__ == "__main__":
    print(build())
