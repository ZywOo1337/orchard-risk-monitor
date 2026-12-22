from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
EXTERNAL_DIR = DATA_DIR / "external"
PROCESSED_DIR = DATA_DIR / "processed"
VALIDATION_DIR = DATA_DIR / "validation"
OUTPUTS_DIR = PROJECT_ROOT / "outputs"
FIGURES_DIR = OUTPUTS_DIR / "figures"
TABLES_DIR = OUTPUTS_DIR / "tables"
MODELS_DIR = PROJECT_ROOT / "models"
DOCS_DIR = PROJECT_ROOT / "docs"
FINAL_DIR = PROJECT_ROOT / "final_submission"
RESULTS_DIR = PROJECT_ROOT / "results"
RESULT_TABLES_DIR = RESULTS_DIR / "tables"
RESULT_FIGURES_DIR = RESULTS_DIR / "figures"
RESULT_PREDICTIONS_DIR = RESULTS_DIR / "predictions"
RESULT_LOGS_DIR = RESULTS_DIR / "logs"

RAW_DATA_PATH = RAW_DIR / "主数据_原始_GB18030.csv"
TARGET = "风险等级"
ID_COLUMN = "地块ID"
PEST_COLUMN = "病虫害类型"
VARIETY_COLUMN = "果树品种"

RISK_ORDER = ["低", "中", "高"]
RISK_TO_INT = {name: idx for idx, name in enumerate(RISK_ORDER)}
INT_TO_RISK = {idx: name for name, idx in RISK_TO_INT.items()}

RAW_NUMERIC_COLUMNS = [
    "平均气温",
    "相对湿度",
    "降水量",
    "日照时数",
    "土壤湿度",
    "风速",
    "近7天病株数",
    "近7天虫口密度",
    "近30天用药次数",
]

DERIVED_NUMERIC_COLUMNS = [
    "湿热胁迫指数",
    "高湿低光风险指数",
    "降水土壤湿度耦合",
    "温湿交互项",
    "风湿扩散指标",
    "病株压力指数",
    "虫害压力指数",
    "病虫综合压力指数",
    "防控响应效率",
    "用药强度",
] + [
    f"品种_{variety}_{feature}交互"
    for variety in ["苹果", "梨", "柑橘", "桃"]
    for feature in ["平均气温", "相对湿度", "近7天病株数", "近7天虫口密度"]
]

MODEL_A_FEATURES = [VARIETY_COLUMN] + RAW_NUMERIC_COLUMNS
MODEL_B_FEATURES = [VARIETY_COLUMN, PEST_COLUMN] + RAW_NUMERIC_COLUMNS

RANDOM_STATE = 42
TEST_SIZE = 0.20
CV_FOLDS = 5


def ensure_directories() -> None:
    for path in [
        PROCESSED_DIR,
        VALIDATION_DIR,
        FIGURES_DIR,
        TABLES_DIR,
        MODELS_DIR,
        DOCS_DIR,
        FINAL_DIR,
        OUTPUTS_DIR / "shap",
        OUTPUTS_DIR / "roc",
        OUTPUTS_DIR / "pr",
        OUTPUTS_DIR / "confusion_matrix",
        OUTPUTS_DIR / "calibration",
        OUTPUTS_DIR / "model_reports",
        RESULTS_DIR,
        RESULT_TABLES_DIR,
        RESULT_FIGURES_DIR,
        RESULT_PREDICTIONS_DIR,
        RESULT_LOGS_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)
