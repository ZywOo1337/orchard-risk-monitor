"""一键运行 E1—E13；E11 首次运行会提取 MobileNet 特征并较慢。"""
from pathlib import Path
import os
import sys
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from competition_experiments import run_first_priority
from competition_extended import run_extended
from train_mobilenet_auxiliary import main as run_e11

run_first_priority()
run_extended()
run_e11()
