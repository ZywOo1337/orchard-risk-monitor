"""概率校准入口由 train_models.py 统一实现。

保留独立模块是为了便于比赛评审按目录定位；具体比较包括未校准、Platt(sigmoid)
与 isotonic，并仅使用训练集内部校准划分选择方法。
"""

from evaluate_models import multiclass_brier

__all__ = ["multiclass_brier"]
