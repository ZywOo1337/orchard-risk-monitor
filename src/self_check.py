"""解压后的项目级快速自检：数据、模型、预测与关键成果。"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from config import MODEL_A_FEATURES, MODEL_B_FEATURES, PROJECT_ROOT, RISK_ORDER
from batch_workflow import build_patrol_queue, make_import_template, validate_batch_input
from competition_experiments import STAGES
from decision_audit import make_batch_ticket, make_decision_ticket
from operation_store import (
    initialize_operation_db,
    load_operation_summary,
    load_patrol_tasks,
    save_decision_record,
    save_patrol_batch,
    update_patrol_task,
)
from image_auxiliary import (
    find_apple_dataset_root,
    load_auxiliary_bundle,
    load_mobilenet_bundle,
    predict_leaf_image,
    predict_leaf_image_mobilenet,
)
from PIL import Image

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")


REQUIRED_FILES = [
    "data/processed/主数据_UTF8.csv",
    "data/processed/标准化最终数据集.csv",
    "data/metadata/数据资产目录.json",
    "data/validation/NASA_POWER_洛川独立气象情景_2025生长季.csv",
    "models/environment_warning_model.pkl",
    "models/comprehensive_diagnosis_model.pkl",
    "models/model_metadata.json",
    "models/apple_leaf_auxiliary_model.pkl",
    "models/apple_leaf_mobilenet_v3_small.pth",
    "models/competition_A0_deployment_model.pkl",
    "models/competition_A1_deployment_model.pkl",
    "models/competition_B_deployment_model.pkl",
    "data/external/public_datasets/PlantVillage/apple_subset_manifest.csv",
    "outputs/image_auxiliary/苹果叶片模型指标.json",
    "outputs/tables/模型性能对比表.xlsx",
    "outputs/tables/异常地块清单.xlsx",
    "docs/项目研究报告.docx",
    "docs/智慧果园病虫害预警与精准防控决策分析_高水平竞赛报告.docx",
    "results/experiment_summary.md",
    "scripts/run_all_experiments.py",
    "app/app.py",
    "src/batch_workflow.py",
    "src/decision_audit.py",
    "src/operation_store.py",
    "src/review_store.py",
    "settings/operation_settings.json",
    "templates/果盾智防_A0_批量导入模板.csv",
    "templates/果盾智防_A1_批量导入模板.csv",
]

REQUIRED_FIGURES = [
    "fig_stage_increment.png",
    "fig_model_comparison.png",
    "fig_feature_ablation.png",
    "fig_risk_index_distribution.png",
    "fig_risk_index_bins.png",
    "fig_coverage_performance.png",
    "fig_error_capture.png",
    "fig_shap_top10.png",
    "fig_repeated_cv.png",
    "fig_visual_comparison.png",
    "fig_decision_strategy.png",
    "fig_regional_scenario.png",
    "fig_leave_one_variety.png",
    "fig_permutation.png",
    "fig_noise_robustness.png",
    "fig_missing_robustness.png",
    "fig_feature_stability.png",
    "fig_threshold_tradeoff.png",
]

REQUIRED_EXPERIMENT_TABLES = [
    "E1_stage_increment.csv",
    "E2_model_comparison.csv",
    "E3_feature_ablation.csv",
    "E4_repeated_cv_summary.csv",
    "E5_risk_index_validation.csv",
    "E6_selective_prediction.csv",
    "E7_noise_robustness.csv",
    "E8_leave_one_variety.csv",
    "E9_permutation_test.csv",
    "E10_global_feature_importance.csv",
    "E11_visual_model_comparison.csv",
    "E12_decision_strategy.csv",
    "E13_regional_temporal_scenarios.csv",
]


def check_probability(name: str, model, frame: pd.DataFrame, features: list[str]) -> None:
    probabilities = np.asarray(model.predict_proba(frame.loc[:, features].head(3)))
    if probabilities.shape != (3, 3):
        raise AssertionError(f"{name}概率矩阵形状异常：{probabilities.shape}")
    if not np.allclose(probabilities.sum(axis=1), 1.0, atol=1e-6):
        raise AssertionError(f"{name}概率之和不为1")
    prediction = np.asarray(model.predict(frame.loc[:, features].head(3)))
    if np.issubdtype(prediction.dtype, np.integer):
        if not set(map(int, prediction)).issubset(set(range(len(RISK_ORDER)))):
            raise AssertionError(f"{name}输出了未知类别编码：{prediction}")
        labels = [RISK_ORDER[int(code)] for code in prediction]
    else:
        labels = list(map(str, prediction))
        if not set(labels).issubset(set(RISK_ORDER)):
            raise AssertionError(f"{name}输出了未知风险等级：{prediction}")
    print(f"[通过] {name}预测：概率形状{probabilities.shape}，类别={labels}")


def main() -> int:
    print(f"项目目录：{PROJECT_ROOT}")
    missing = [rel for rel in REQUIRED_FILES if not (PROJECT_ROOT / rel).is_file()]
    if missing:
        print("[失败] 缺少关键文件：")
        for rel in missing:
            print(f"  - {rel}")
        return 1
    print(f"[通过] {len(REQUIRED_FILES)}个关键文件均存在")

    missing_figures = [name for name in REQUIRED_FIGURES if not (PROJECT_ROOT / "results" / "figures" / name).is_file()]
    if missing_figures:
        raise AssertionError(f"缺少要求的实验图：{missing_figures}")
    missing_tables = [name for name in REQUIRED_EXPERIMENT_TABLES if not (PROJECT_ROOT / "results" / "tables" / name).is_file()]
    if missing_tables:
        raise AssertionError(f"缺少E1—E13关键结果表：{missing_tables}")
    print(f"[通过] 18张学术图与E1—E13关键结果表齐全")

    data = pd.read_csv(
        PROJECT_ROOT / "data" / "processed" / "主数据_UTF8.csv",
        encoding="utf-8-sig",
        dtype={"病虫害类型": str},
    )
    if data.shape != (300, 13):
        raise AssertionError(f"主数据形状异常：{data.shape}")
    if data.isna().any().any() or data.duplicated().any():
        raise AssertionError("主数据出现缺失值或完全重复行")
    print("[通过] 主数据：300行×13列，无缺失、无完全重复")

    model_a = joblib.load(PROJECT_ROOT / "models" / "environment_warning_model.pkl")
    model_b = joblib.load(PROJECT_ROOT / "models" / "comprehensive_diagnosis_model.pkl")
    check_probability("模型A", model_a, data, MODEL_A_FEATURES)
    check_probability("模型B", model_b, data, MODEL_B_FEATURES)

    for stage in ["A0", "A1", "B"]:
        competition_model = joblib.load(PROJECT_ROOT / "models" / f"competition_{stage}_deployment_model.pkl")
        check_probability(f"竞赛{stage}阶段模型", competition_model, data, STAGES[stage]["features"])

    sampled = data.sample(n=12, random_state=20260813).reset_index(drop=True)
    intake_batch = sampled.loc[:, STAGES["A1"]["features"]].copy()
    intake_batch.insert(0, "采集时间", [(pd.Timestamp("2026-08-13 08:00") + pd.Timedelta(minutes=i)).strftime("%Y-%m-%d %H:%M:%S") for i in range(12)])
    intake_batch.insert(0, "果园/区域编码", "SELF-CHECK")
    intake_batch.insert(0, "地块编号", [f"SELF-{i + 1:03d}" for i in range(12)])
    valid_batch, intake_issues = validate_batch_input(intake_batch, data, "A1")
    if len(valid_batch) != 12 or not intake_issues.empty:
        raise AssertionError("带运营元数据的批量导入未通过字段校验")
    if not {"地块编号", "果园/区域编码", "采集时间"}.issubset(make_import_template(data, "A1").columns):
        raise AssertionError("批量模板缺少运营元数据字段")
    a1_model = joblib.load(PROJECT_ROOT / "models" / "competition_A1_deployment_model.pkl")
    a1_oof = pd.read_csv(PROJECT_ROOT / "results" / "predictions" / "oof_predictions_A1.csv")
    queue = build_patrol_queue(
        valid_batch, data, "A1", a1_model,
        float(a1_oof["预测可靠度C"].quantile(.20)),
    )
    if len(queue) != 12 or not {"巡查序号", "巡查优先级", "风险指数R", "预测可靠度C"}.issubset(queue.columns):
        raise AssertionError("批量巡查队列生成异常")
    single_ticket = make_decision_ticket(
        stage="A1", input_snapshot=valid_batch.iloc[0].to_dict(), result_summary={"测试": "通过"},
    )
    batch_ticket = make_batch_ticket(stage="A1", batch_size=len(queue), queue_summary={"队列行数": len(queue)})
    if not single_ticket["决策单号"].startswith("GDZF-A1-") or not batch_ticket["批次单号"].startswith("GDZF-BATCH-A1-"):
        raise AssertionError("决策追溯凭证编号异常")
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = Path(tmp_dir) / "operation.sqlite3"
        initialize_operation_db(db_path)
        single_record = {
            "阶段": "A1", "最终风险": "中", "风险指数R": 50.0, "预测可靠度C": 0.8,
            "复核状态": "常规处置", "复核原因": ["自检"], "输入": valid_batch.iloc[0].to_dict(),
        }
        operational = {"地块编号": "SELF-001", "果园/区域编码": "SELF-CHECK", "采集时间": "2026-08-13 08:00:00", "数据来源": "自检"}
        if not save_decision_record(single_ticket, operational, single_record, db_path):
            raise AssertionError("单地块研判未写入运营台账")
        _, inserted = save_patrol_batch(batch_ticket, queue, "self_check.csv", db_path)
        tasks = load_patrol_tasks(db_path=db_path)
        if inserted != 12 or len(tasks) != 12:
            raise AssertionError("巡查任务未完整写入运营台账")
        if not update_patrol_task(tasks.iloc[0]["任务编号"], "待巡查", "巡查人员", "自检", db_path):
            raise AssertionError("巡查任务状态更新失败")
        summary = load_operation_summary(db_path)
        if summary["研判记录"] != 1 or summary["未关闭任务"] != 12:
            raise AssertionError("运营驾驶舱汇总异常")
    print("[通过] 真实批量校验、决策留痕、任务入库与状态流转可用")

    metadata = json.loads(
        (PROJECT_ROOT / "models" / "model_metadata.json").read_text(encoding="utf-8")
    )
    if not metadata:
        raise AssertionError("模型元数据为空")
    print("[通过] 模型元数据可读取")

    manifest = pd.read_csv(
        PROJECT_ROOT / "data" / "external" / "public_datasets" / "PlantVillage" / "apple_subset_manifest.csv",
        encoding="utf-8-sig",
    )
    if len(manifest) != 3171 or set(manifest["label_zh"]) != {"苹果黑星病", "苹果黑腐病", "雪松苹果锈病", "健康叶片"}:
        raise AssertionError("苹果叶片清单的数量或类别异常")
    try:
        image_root = find_apple_dataset_root()
        sample_path = image_root / manifest.iloc[0]["relative_path"]
        with Image.open(sample_path) as sample:
            smoke_image = sample.convert("RGB")
        sample_note = "本地真实样例"
    except FileNotFoundError:
        # 比赛精简包不重复分发约828MB原始图像；仍验证特征链与模型概率接口。
        smoke_image = Image.new("RGB", (128, 128), color=(118, 154, 96))
        sample_note = "内存烟雾测试图（精简包未附原始图像）"
    result = predict_leaf_image(smoke_image, load_auxiliary_bundle())
    probabilities = np.asarray(list(result["类别概率"].values()), dtype=float)
    if probabilities.shape != (4,) or not np.isclose(probabilities.sum(), 1.0, atol=1e-6):
        raise AssertionError("苹果叶片辅助模型概率输出异常")
    print(f"[通过] 苹果叶片辅助模型：3171张、4类别，{sample_note}预测={result['预测类别']}")

    mobile_result = predict_leaf_image_mobilenet(smoke_image, load_mobilenet_bundle())
    mobile_probabilities = np.asarray(list(mobile_result["类别概率"].values()), dtype=float)
    if mobile_probabilities.shape != (4,) or not np.isclose(mobile_probabilities.sum(), 1.0, atol=1e-6):
        raise AssertionError("MobileNetV3苹果叶片模型概率输出异常")
    threshold = float(mobile_result["人工复核阈值"])
    if not 0.0 < threshold < 1.0:
        raise AssertionError(f"MobileNetV3人工复核阈值异常：{threshold}")
    print(f"[通过] MobileNetV3视觉模型：4类别概率归一，复核阈值={threshold:.3f}")
    print("\n自检结论：主数据、三阶段模型、视觉模型、E1—E13结果、学术图和报告均可用。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"[失败] {type(exc).__name__}: {exc}")
        sys.exit(1)
