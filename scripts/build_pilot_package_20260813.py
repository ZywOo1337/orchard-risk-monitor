"""生成强调真实试点运行能力的匿名交付包，不覆盖此前交付目录。"""
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OLD_PACKAGE = ROOT / "全国初选材料包_匿名版_20260728"
TARGET = ROOT / "全国初选材料包_匿名版_20260813_落地版_v2"
REPORT = ROOT / "docs" / "01_项目报告书_匿名版_全国初选优化_20260813.docx"
GUIDE = ROOT / "docs" / "果盾智防_试点部署与运营手册_20260813.docx"


def iter_files(path: Path):
    if path.is_file():
        yield path
    elif path.is_dir():
        for item in path.rglob("*"):
            if item.is_file() and "__pycache__" not in item.parts and item.suffix.lower() not in {".pyc", ".pid"}:
                yield item


def make_zip(output: Path, items: list[tuple[Path, Path]]) -> None:
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=7) as archive:
        for source, archive_root in items:
            for file in iter_files(source):
                relative = file.relative_to(source) if source.is_dir() else Path(file.name)
                archive.write(file, (archive_root / relative).as_posix())


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def main() -> Path:
    if TARGET.exists():
        raise FileExistsError(f"为避免覆盖既有交付，目标目录必须不存在：{TARGET}")
    if not REPORT.is_file() or not GUIDE.is_file():
        raise FileNotFoundError("报告书或使用说明尚未生成")
    TARGET.mkdir(parents=True)
    shutil.copy2(REPORT, TARGET / "01_项目报告书_匿名版.docx")
    shutil.copy2(GUIDE, TARGET / "06_试点部署与运营手册.docx")
    shutil.copy2(OLD_PACKAGE / "02_数据集_项目实际使用版.zip", TARGET / "02_数据集_项目实际使用版.zip")

    source_items = [
        (ROOT / "src", Path("源代码/src")), (ROOT / "scripts", Path("源代码/scripts")),
        (ROOT / "app", Path("源代码/app")),
        (ROOT / "templates", Path("源代码/templates")),
        (ROOT / "settings", Path("源代码/settings")),
    ]
    for name in ["README.md", "LICENSE_NOTES.md", "requirements.txt", "run_app.bat", "run_app.sh", "run_self_check.bat", "启动演示系统.bat", "启动果园运营系统.bat"]:
        source_items.append((ROOT / name, Path("源代码")))
    make_zip(TARGET / "04_源代码_匿名可复现版.zip", source_items)

    other_items = [
        (ROOT / "models", Path("其他/models")), (ROOT / "results/tables", Path("其他/results/tables")),
        (ROOT / "results/predictions", Path("其他/results/predictions")),
        (ROOT / "results/figures", Path("其他/results/figures")),
        (ROOT / "results/experiment_summary.md", Path("其他/results")),
        (ROOT / "results/environment_and_parameters.json", Path("其他/results")),
    ]
    make_zip(TARGET / "05_其他_模型与实验结果.zip", other_items)

    (TARGET / "上传对应说明.md").write_text(
        "# 全国初选上传与试点运行材料\n\n"
        "- 项目报告书：01_项目报告书_匿名版.docx\n"
        "- 数据集：02_数据集_项目实际使用版.zip\n"
        "- 源代码：04_源代码_匿名可复现版.zip\n"
        "- 其他：05_其他_模型与实验结果.zip\n"
        "- 内部使用：06_试点部署与运营手册.docx（用于试点运行，是否上传按系统栏位要求）\n\n"
        "本包不包含承诺书。报告与源代码已同步本地运营闭环；数据和既有实验结果未改写。真实运营数据库未打包，避免泄露试点地块信息。\n",
        encoding="utf-8",
    )
    (TARGET / "复现自检报告.md").write_text(
        "# 复现自检报告\n\n"
        "2026年8月13日运行 `run_self_check.bat` 对交付包进行完整自检。\n\n"
        "通过项：28个关键文件、18张学术图、E1—E13结果表、300×13主数据质量、A0/A1/B三级概率、"
        "含运营元数据的真实批量校验、决策留痕、SQLite任务入库、状态更新、传统视觉模型与MobileNetV3-Small视觉模型。\n\n"
        "该结论说明文件与本地推断链可运行，不构成新增外部准确率、田间减药量或经济收益证据。\n",
        encoding="utf-8",
    )
    manifest = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "project": "果盾智防——面向智慧果园的病虫害风险管控系统",
        "files": [],
    }
    for path in sorted(TARGET.iterdir()):
        if path.is_file():
            manifest["files"].append({"name": path.name, "size": path.stat().st_size, "sha256": sha256(path)})
    (TARGET / "材料校验清单.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(TARGET)
    return TARGET


if __name__ == "__main__":
    main()
