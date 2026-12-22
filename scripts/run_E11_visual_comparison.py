from pathlib import Path
import os
import sys
os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from experiment_cli import run_named
run_named("E11")
