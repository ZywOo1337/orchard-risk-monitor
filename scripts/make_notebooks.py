from pathlib import Path

import nbformat as nbf


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "notebooks"
OUT.mkdir(parents=True, exist_ok=True)

SPECS = [
    ("01_data_audit.ipynb", "数据质量审查", "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path.cwd().parent / 'src'))\nfrom data_loader import load_raw_data\nfrom data_audit import data_quality_tables, leakage_analysis\ndf=load_raw_data(); data_quality_tables(df)['概览'], leakage_analysis(df)['cramers_v']"),
    ("02_external_data.ipynb", "外部真实数据", "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path.cwd().parent / 'src'))\nfrom external_data_loader import save_external_weather\n# save_external_weather()  # 需要联网时取消注释"),
    ("03_data_cleaning.ipynb", "数据清洗", "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path.cwd().parent / 'src'))\nfrom data_loader import load_raw_data\nfrom data_audit import cleaning_log\ndf=load_raw_data(); cleaning_log(df)"),
    ("04_eda.ipynb", "探索性分析", "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path.cwd().parent / 'src'))\nfrom data_loader import load_raw_data\nfrom run_pipeline import plot_eda\ndf=load_raw_data(); plot_eda(df)"),
    ("05_feature_engineering.ipynb", "农业特征工程", "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path.cwd().parent / 'src'))\nfrom data_loader import load_raw_data\nfrom feature_engineering import add_descriptive_features\nadd_descriptive_features(load_raw_data()).head()"),
    ("06_model_training.ipynb", "双模型训练", "from pathlib import Path\nimport sys\nsys.path.insert(0, str(Path.cwd().parent / 'src'))\nfrom data_loader import load_raw_data\nfrom train_models import train_model_system\nfrom config import RISK_TO_INT\ndf=load_raw_data(); y=df['风险等级'].map(RISK_TO_INT).to_numpy()\n# result_a=train_model_system(df,y,'模型A_环境先验预警')"),
    ("07_model_evaluation.ipynb", "模型评估与稳健性", "from pathlib import Path\nimport pandas as pd\nroot=Path.cwd().parent\npd.read_csv(root/'outputs/tables/双模型性能对比.csv', encoding='utf-8-sig')"),
    ("08_shap_analysis.ipynb", "TreeSHAP解释", "from pathlib import Path\nimport pandas as pd\nroot=Path.cwd().parent\npd.read_csv(root/'outputs/tables/SHAP_Top特征.csv', encoding='utf-8-sig').head(10)"),
    ("09_decision_engine.ipynb", "精准防控决策", "from pathlib import Path\nimport pandas as pd\nroot=Path.cwd().parent\npd.read_csv(root/'data/processed/精准防控建议.csv', encoding='utf-8-sig').head()"),
    ("10_scenario_analysis.ipynb", "减药增效情景", "from pathlib import Path\nimport pandas as pd\nroot=Path.cwd().parent\npd.read_csv(root/'outputs/tables/减药增效情景指标.csv', encoding='utf-8-sig')"),
]

for filename, title, code in SPECS:
    nb = nbf.v4.new_notebook()
    nb["metadata"]["kernelspec"] = {"display_name":"Python 3","language":"python","name":"python3"}
    nb["cells"] = [
        nbf.v4.new_markdown_cell(f"# {title}\n\n本Notebook是完整流水线的可审阅入口。正式结果由`src/run_pipeline.py`统一生成，避免Notebook执行顺序造成状态漂移。"),
        nbf.v4.new_code_cell(code),
        nbf.v4.new_markdown_cell("> 注意：主数据缺少时间、地区、经纬度和病虫害编码名称。不得虚构空间分布、外部标签验证或具体农药处方。"),
    ]
    nbf.write(nb, OUT / filename)

print(f"created {len(SPECS)} notebooks")
