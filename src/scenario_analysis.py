from __future__ import annotations

import pandas as pd


DISCLAIMER = "以上结果属于基于模型和规则的情景模拟，不代表真实生产实验测得的实际减药效果。"


def simulate_spray_scenarios(predictions: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """比较统一每地块一次施药与分级策略；不推断真实减药率。"""
    risk = predictions["最终风险等级"]
    n = len(predictions)
    traditional = n
    precise = int((risk == "高").sum())
    medium_watch = int((risk == "中").sum())
    low_avoid = int((risk == "低").sum())
    avoided = traditional - precise
    summary = pd.DataFrame([
        ["传统统一施药", traditional, n, 0, "所有地块在本轮统一施药（情景基线）"],
        ["风险分级精准防控", precise, n, avoided, "仅高风险地块进入核查与阈值确认后的施药候选；中低风险优先监测/绿色防控"],
    ], columns=["情景", "本轮施药候选地块数", "总地块数", "潜在避免非必要施药地块次", "规则说明"])
    indicators = pd.DataFrame([
        ["低风险地块数", low_avoid, "优先监测，不立即施药"],
        ["中风险地块数", medium_watch, "缩短巡查周期，达到阈值后精准干预"],
        ["高风险提前识别数", precise, "优先现场核查"],
        ["潜在避免非必要施药地块次", avoided, "相对统一施药情景的模型规则估算"],
        ["潜在施药候选占比", precise / n if n else 0, "不等于真实施药比例或真实减药率"],
        ["低风险地块潜在免施药占比", low_avoid / max((risk == "低").sum(), 1), "规则设定值；非田间试验结果"],
        ["声明", DISCLAIMER, "必须随结果展示"],
    ], columns=["指标", "数值", "解释"])
    return summary, indicators
