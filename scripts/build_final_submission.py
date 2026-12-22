"""构建可直接提交、可运行且不重复打包828MB原始图像的竞赛交付包。"""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FINAL_ROOT = ROOT / "final_submission"
TARGET = FINAL_ROOT / "高水平竞赛作品_20260715"
ZIP_PATH = FINAL_ROOT / "智慧果园病虫害预警与精准防控决策分析_高水平竞赛提交包.zip"


def copy_file(relative: str) -> None:
    source = ROOT / relative
    if not source.is_file():
        raise FileNotFoundError(source)
    destination = TARGET / relative
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, destination)


def copy_tree(relative: str, *, suffixes: set[str] | None = None) -> None:
    source_root = ROOT / relative
    if not source_root.is_dir():
        raise FileNotFoundError(source_root)
    for source in source_root.rglob("*"):
        if not source.is_file() or "__pycache__" in source.parts:
            continue
        if suffixes is not None and source.suffix.lower() not in suffixes:
            continue
        destination = TARGET / source.relative_to(ROOT)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def write_package_notes() -> None:
    notice = """# 数据包说明

本提交包保留赛题主数据、NASA POWER洛川独立气象情景、PlantVillage苹果子集清单、数据卡、两套已提取视觉特征和MobileNet骨干权重，可直接运行现有模型、自检和系统。

完整PlantVillage原始压缩包约828MB、解压后55,448张图像，已保存在原项目目录：
`data/external/public_datasets/PlantVillage/Plant_leaf_diseases_dataset_without_augmentation.zip`。

为避免提交压缩包膨胀，本包不重复包含该原始压缩包及解压图像。苹果子集共3,171张，类别与近重复组隔离划分均记录在`apple_subset_manifest.csv`；视觉复现实验可复用随包提供的NPZ特征缓存。如需从原图重提特征，请把原始数据恢复到数据卡所述目录。
"""
    checklist = """# 高水平竞赛交付清单

- 主报告：`docs/智慧果园病虫害预警与精准防控决策分析_高水平竞赛报告.docx`
- 总结索引：`results/experiment_summary.md`
- 13组实验：`scripts/run_E1_stage_increment.py`至`run_E13_regional_scenario.py`
- 一键实验：`python scripts/run_all_experiments.py`
- 项目自检：`python src/self_check.py`
- 系统启动：`streamlit run app/app.py`
- 三阶段模型：`models/competition_A0/A1/B_deployment_model.pkl`
- 视觉模型：`models/apple_leaf_mobilenet_v3_small.pth`
- 实验成果：`results/tables`、`results/predictions`、`results/figures`（18张实验学术图与1张4×4真实叶片样本矩阵）
- 报告复现：`scripts/make_report_figures_v2.py`、`make_apple_leaf_montage.py`与`make_competition_report.py`

推荐先创建虚拟环境并执行`pip install -r requirements.txt`，再运行项目自检。所有性能结论均以OOF、独立测试或明确标注的情景分析为准；B阶段不得解释为提前预警，PlantVillage同源结果不得解释为自然果园外部精度，资源策略不得解释为真实减药比例。
"""
    (TARGET / "数据包说明.md").write_text(notice, encoding="utf-8")
    (TARGET / "交付清单.md").write_text(checklist, encoding="utf-8")


def build() -> tuple[Path, Path]:
    FINAL_ROOT.mkdir(parents=True, exist_ok=True)
    if TARGET.exists():
        if TARGET.resolve().parent != FINAL_ROOT.resolve():
            raise RuntimeError(f"拒绝清理非交付目录：{TARGET}")
        shutil.rmtree(TARGET)
    TARGET.mkdir(parents=True)

    for relative in [
        "README.md",
        "LICENSE_NOTES.md",
        "requirements.txt",
        "run_app.bat",
        "run_app.sh",
        "run_self_check.bat",
    ]:
        copy_file(relative)

    copy_tree("src", suffixes={".py"})
    copy_tree("scripts", suffixes={".py"})
    copy_tree("app", suffixes={".py"})
    copy_tree("models")
    copy_tree("results")
    copy_tree("docs")
    copy_tree("outputs")
    copy_tree("data/processed")
    copy_tree("data/validation")

    for optional in ["data/data_dictionary", "data/external/pest_control_knowledge_base.csv"]:
        source = ROOT / optional
        if source.is_dir():
            copy_tree(optional)
        elif source.is_file():
            copy_file(optional)

    pv = "data/external/public_datasets/PlantVillage"
    for name in [
        "DATASET_CARD.md",
        "apple_subset_manifest.csv",
        "apple_features_hog_hsv_lbp.npz",
        "apple_features_mobilenet_v3_small_imagenet.npz",
        "mobilenet_v3_small_backbone.pth",
        "leaf-map.json",
    ]:
        copy_file(f"{pv}/{name}")

    write_package_notes()
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for path in sorted(TARGET.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(FINAL_ROOT))
    return TARGET, ZIP_PATH


if __name__ == "__main__":
    folder, archive = build()
    print(folder)
    print(archive)
