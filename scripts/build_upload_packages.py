"""按竞赛系统栏位生成匿名上传材料，不包含承诺书。"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from docx import Document


ROOT = Path(__file__).resolve().parents[1]
FINAL_ROOT = ROOT / "final_submission"
TARGET = FINAL_ROOT / "按栏位上传_匿名版_20260715"
REPORT_SOURCE = ROOT / "docs" / "智慧果园病虫害预警与精准防控决策分析_高水平竞赛报告.docx"
REPORT_OUTPUT = TARGET / "01_项目报告书_匿名版.docx"


def replace_paragraph_text(paragraph, new_text: str) -> None:
    """保留段落及首个文字Run的版式，仅替换可见文字。"""
    if paragraph.runs:
        paragraph.runs[0].text = new_text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(new_text)


def replace_cell_vertical_text(cell, text: str) -> None:
    """保留竖排评分单元格的四段结构与原有段落格式。"""
    while len(cell.paragraphs) < len(text):
        cell.add_paragraph()
    for index, paragraph in enumerate(cell.paragraphs):
        replace_paragraph_text(paragraph, text[index] if index < len(text) else "")


def anonymize_report() -> Path:
    if not REPORT_SOURCE.is_file():
        raise FileNotFoundError(REPORT_SOURCE)
    doc = Document(str(REPORT_SOURCE))

    exact_paragraphs = {
        "\u6e56\u5357\u5de5\u5546\u5927\u5b66": "高水平数据要素竞赛",
        "《机器学习与深度学习》课程报告": "项目报告书",
        "\u4eba\u5de5\u667a\u80fd\u4e0e\u673a\u5668\u4eba\u5b66\u9662": "匿名参赛作品",
        "课程论文评审表": "项目报告评审表",
    }
    for paragraph in doc.paragraphs:
        if paragraph.text in exact_paragraphs:
            replace_paragraph_text(paragraph, exact_paragraphs[paragraph.text])

    # 保持模板两页前置结构与后续静态目录页码不变，只将身份字段改为匿名项目字段。
    labels = ["作品编号:", "参赛赛道:", "作品类别:", "提交版本:", "数据来源:", "提交日期:"]
    if doc.tables:
        info_table = doc.tables[0]
        for row, label in zip(info_table.rows, labels):
            replace_paragraph_text(row.cells[0].paragraphs[0], label)

    replacements = {
        "学校和学院": "竞赛组织方",
        "学校": "竞赛",
        "学院": "组委会",
        "课程设计文档规范要求": "竞赛项目报告规范要求",
        "评阅老师": "评审专家",
        "综合成绩评定": "综合评价结论",
        "论文查重率": "报告相似度",
        "考勤满勤": "材料完整",
        "考勤90%到": "材料较完整",
        "考勤80%到": "材料基本完整",
        "考勤70%到": "材料存在少量缺项",
        "考勤70%以下": "材料缺项较多",
        "上课不迟到、早退，认真专注。": "证据充分，复现说明清晰。",
        "态度良好，上课较认真专注": "证据较充分，复现说明较清晰",
        "态度正等工作较认真负责": "证据基本完整，复现说明可用",
        "态度一般，学习较认真。": "证据存在不足，复现说明较弱。",
        "态度差，课堂不专注，存在玩手机等非课堂行为。": "证据链不完整，复现说明缺失。",
    }
    if len(doc.tables) > 1:
        review_table = doc.tables[1]
        replace_cell_vertical_text(review_table.rows[0].cells[0], "评价维度")
        for row_index in (1, 2):
            replace_cell_vertical_text(review_table.rows[row_index].cells[0], "材料规范")
        for row_index in (3, 4):
            replace_cell_vertical_text(review_table.rows[row_index].cells[0], "项目质量")
        for row in review_table.rows:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    updated = paragraph.text
                    for old, new in replacements.items():
                        updated = updated.replace(old, new)
                    if updated != paragraph.text:
                        replace_paragraph_text(paragraph, updated)

    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""
    doc.core_properties.comments = ""
    TARGET.mkdir(parents=True, exist_ok=True)
    doc.save(str(REPORT_OUTPUT))
    return REPORT_OUTPUT


def iter_files(path: Path):
    if path.is_file():
        yield path
    elif path.is_dir():
        for item in path.rglob("*"):
            if item.is_file() and "__pycache__" not in item.parts and item.suffix.lower() not in {".pyc", ".pid"}:
                yield item


def make_zip(output: Path, items: list[tuple[Path, Path]]) -> Path:
    if output.exists():
        output.unlink()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for source, arc_root in items:
            for file in iter_files(source):
                relative = file.relative_to(source) if source.is_dir() else Path(file.name)
                archive.write(file, (arc_root / relative).as_posix())
    return output


def write_dataset_note() -> Path:
    note = TARGET / "数据集说明.md"
    note.write_text(
        "# 数据集说明\n\n"
        "本上传包包含赛题主数据及处理结果、数据字段字典、NASA POWER洛川2025生长季独立气象情景、PlantVillage苹果四类3,171张真实叶片图像、近重复组隔离划分清单、数据卡和两套特征缓存。\n\n"
        "PlantVillage四类为苹果黑星病、苹果黑腐病、雪松苹果锈病和健康叶片。完整55,448张原始外部数据归档未重复上传；本包仅保留项目实际使用的苹果子集，并在DATASET_CARD.md中记录来源、许可和证据边界。\n\n"
        "所有文件均为匿名提交材料，不包含姓名、学校或本机用户信息。\n",
        encoding="utf-8",
    )
    return note


def write_upload_note() -> Path:
    note = TARGET / "上传对应说明.md"
    note.write_text(
        "# 系统上传对应说明\n\n"
        "- 项目报告书：01_项目报告书_匿名版.docx\n"
        "- 数据集：02_数据集_项目实际使用版.zip\n"
        "- 源代码：04_源代码_匿名可复现版.zip\n"
        "- 其他：05_其他_模型与实验结果.zip\n\n"
        "本次不准备承诺书。四个上传件均按匿名要求整理。\n",
        encoding="utf-8",
    )
    return note


def build() -> Path:
    if TARGET.exists():
        if TARGET.resolve().parent != FINAL_ROOT.resolve():
            raise RuntimeError(f"拒绝清理非交付目录：{TARGET}")
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)
    anonymize_report()
    dataset_note = write_dataset_note()

    pv = ROOT / "data/external/public_datasets/PlantVillage"
    apple_images = pv / "Plant_leaf_diseases_dataset_without_augmentation/Plant_leave_diseases_dataset_without_augmentation"
    dataset_items = [
        (ROOT / "data/processed", Path("数据集/data/processed")),
        (ROOT / "data/validation", Path("数据集/data/validation")),
        (ROOT / "data/data_dictionary", Path("数据集/data/data_dictionary")),
        (ROOT / "data/external/pest_control_knowledge_base.csv", Path("数据集/data/external")),
        (pv / "DATASET_CARD.md", Path("数据集/data/external/public_datasets/PlantVillage")),
        (pv / "apple_subset_manifest.csv", Path("数据集/data/external/public_datasets/PlantVillage")),
        (pv / "apple_features_hog_hsv_lbp.npz", Path("数据集/data/external/public_datasets/PlantVillage")),
        (pv / "apple_features_mobilenet_v3_small_imagenet.npz", Path("数据集/data/external/public_datasets/PlantVillage")),
        (pv / "leaf-map.json", Path("数据集/data/external/public_datasets/PlantVillage")),
        (dataset_note, Path("数据集")),
    ]
    for class_dir in sorted(apple_images.glob("Apple___*")):
        dataset_items.append((class_dir, Path("数据集/data/external/public_datasets/PlantVillage/apple_images") / class_dir.name))
    make_zip(TARGET / "02_数据集_项目实际使用版.zip", dataset_items)

    source_items = [
        (ROOT / "src", Path("源代码/src")),
        (ROOT / "scripts", Path("源代码/scripts")),
        (ROOT / "app", Path("源代码/app")),
    ]
    for name in ["README.md", "LICENSE_NOTES.md", "requirements.txt", "run_app.bat", "run_app.sh", "run_self_check.bat"]:
        source_items.append((ROOT / name, Path("源代码")))
    make_zip(TARGET / "04_源代码_匿名可复现版.zip", source_items)

    other_items = [
        (ROOT / "models", Path("其他/models")),
        (ROOT / "results/tables", Path("其他/results/tables")),
        (ROOT / "results/predictions", Path("其他/results/predictions")),
        (ROOT / "results/figures", Path("其他/results/figures")),
        (ROOT / "results/experiment_summary.md", Path("其他/results")),
        (ROOT / "results/environment_and_parameters.json", Path("其他/results")),
    ]
    make_zip(TARGET / "05_其他_模型与实验结果.zip", other_items)
    write_upload_note()
    return TARGET


if __name__ == "__main__":
    print(build())
