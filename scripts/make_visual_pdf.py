from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "final_submission" / "可视化成果集.pdf"
pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

FIGURES = [
    ("数据概览", "outputs/figures/02_风险与品种分布.png", "风险等级与果树品种构成"),
    ("环境分层", "outputs/figures/03_环境特征箱线图矩阵.png", "气温、湿度、降水、日照、土壤湿度和风速"),
    ("监测分层", "outputs/figures/04_病虫监测与用药小提琴图.png", "病株、虫口与用药次数"),
    ("病虫压力", "outputs/figures/05_风险压力散点图.png", "病株—虫口与空气—土壤湿度耦合"),
    ("相关结构", "outputs/figures/06_相关性热力图.png", "数值变量Spearman相关性"),
    ("密度分布", "outputs/figures/07_环境特征密度图矩阵.png", "不同风险等级的环境特征密度"),
    ("衍生特征", "outputs/figures/08_衍生压力特征分析.png", "病虫综合压力与防控响应效率"),
    ("风险画像", "outputs/figures/09_风险画像雷达图.png", "三级风险标准化画像"),
    ("标签泄漏", "outputs/figures/01_病虫害类型_风险等级条件概率热力图.png", "病虫害类型编码与风险等级近确定性关联"),
    ("模型A ROC", "outputs/roc/模型A_ROC.png", "固定测试集三级One-vs-Rest ROC"),
    ("模型A 混淆矩阵", "outputs/confusion_matrix/模型A_混淆矩阵.png", "固定测试集分类结果；满分需结合规则化数据风险解释"),
    ("概率校准", "outputs/calibration/模型A_可靠性图.png", "模型A三级风险可靠性图"),
    ("SHAP全局解释", "outputs/shap/SHAP_summary_bar.png", "与模型A同输入、同训练集的XGBoost TreeSHAP"),
    ("SHAP高风险解释", "outputs/shap/SHAP_高风险_beeswarm.png", "正值推动高风险输出"),
    ("湿度非线性", "outputs/shap/SHAP_湿度_dependence.png", "相对湿度对高风险输出的SHAP依赖"),
    ("PDP与ICE", "outputs/shap/PDP_ICE_湿度.png", "湿度和土壤湿度的平均与个体响应"),
    ("苹果叶片外部数据", "outputs/image_auxiliary/苹果叶片数据分布.png", "PlantVillage苹果叶片四类别；2,538张训练、633张近重复组隔离测试"),
    ("苹果叶片辅助识别", "outputs/image_auxiliary/苹果叶片混淆矩阵.png", "独立测试Accuracy 93.05%、Macro F1 92.34%；受控背景结果不等同于自然果园性能"),
]


def fit_image(path, max_w, max_h):
    img = ImageReader(str(path))
    iw, ih = img.getSize()
    scale = min(max_w / iw, max_h / ih)
    return img, iw * scale, ih * scale


def footer(c, page, width):
    c.setFont("STSong-Light", 8)
    c.setFillColor(HexColor("#66756B"))
    c.drawString(34, 20, "智慧果园病虫害预警与精准防控决策分析")
    c.drawRightString(width - 34, 20, f"第 {page} 页")


def build():
    OUT.parent.mkdir(parents=True, exist_ok=True)
    page_size = landscape(A4)
    width, height = page_size
    c = canvas.Canvas(str(OUT), pagesize=page_size)
    c.setTitle("智慧果园病虫害预警与精准防控决策分析 - 可视化成果集")
    c.setFillColor(HexColor("#174D3B")); c.rect(0, 0, width, height, fill=1, stroke=0)
    c.setFillColor(HexColor("#FFFFFF")); c.setFont("STSong-Light", 27)
    c.drawCentredString(width/2, height*0.62, "智慧果园病虫害预警与精准防控决策分析")
    c.setFont("STSong-Light", 18); c.drawCentredString(width/2, height*0.52, "可视化成果集")
    c.setFillColor(HexColor("#D9EBDD")); c.setFont("STSong-Light", 11)
    c.drawCentredString(width/2, height*0.42, "真实数据运行 · 双模型泄漏隔离 · TreeSHAP · 叶片辅助识别 · 情景模拟")
    c.setFillColor(HexColor("#FFF3C8")); c.setFont("STSong-Light", 9)
    c.drawCentredString(width/2, height*0.28, "重要：减药增效结果为模型与规则情景模拟，不代表真实田间实验效果。")
    footer(c, 1, width); c.showPage()

    for page, (title, rel, note) in enumerate(FIGURES, 2):
        c.setFillColor(HexColor("#F7F9F6")); c.rect(0, 0, width, height, fill=1, stroke=0)
        c.setFillColor(HexColor("#1F6B4F")); c.rect(0, height-58, width, 58, fill=1, stroke=0)
        c.setFillColor(HexColor("#FFFFFF")); c.setFont("STSong-Light", 18)
        c.drawString(36, height-39, title)
        c.setFillColor(HexColor("#39584A")); c.setFont("STSong-Light", 9)
        c.drawString(38, 39, note)
        path = ROOT / rel
        if path.exists():
            img, iw, ih = fit_image(path, width-76, height-125)
            c.drawImage(img, (width-iw)/2, 58+(height-125-ih)/2, width=iw, height=ih, preserveAspectRatio=True, mask="auto")
        footer(c, page, width); c.showPage()
    c.save()
    print(OUT)


if __name__ == "__main__":
    build()
