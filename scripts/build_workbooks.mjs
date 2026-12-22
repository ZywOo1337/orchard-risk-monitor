import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const root = path.resolve(import.meta.dirname, "..");
const tables = path.join(root, "outputs", "tables");
const qaDir = path.join(root, "tmp", "xlsx_qa");
await fs.mkdir(qaDir, { recursive: true });

const specs = [
  {
    output: path.join(tables, "数据质量检查表.xlsx"),
    sheets: [
      ["概览", "数据质量_概览.csv"],
      ["字段审查", "数据质量_字段审查.csv"],
      ["数值统计", "数据质量_数值统计.csv"],
      ["类别分布", "数据质量_类别分布.csv"],
      ["Spearman相关", "数据质量_Spearman相关.csv"],
      ["标签交叉表", "标签泄漏_交叉表.csv"],
      ["条件概率", "标签泄漏_条件概率.csv"],
    ],
  },
  { output: path.join(tables, "数据清洗日志.xlsx"), sheets: [["清洗日志", "数据清洗日志.csv"]] },
  {
    output: path.join(tables, "特征筛选结果.xlsx"),
    sheets: [
      ["综合筛选", "特征筛选结果.csv"],
      ["VIF", "VIF共线性检查.csv"],
      ["特征消融", "稳定性_特征消融.csv"],
      ["重复切分", "稳定性_20次重复分层切分.csv"],
      ["留一品种", "稳定性_留一品种外推.csv"],
      ["标签置换", "稳定性_标签置换检验.csv"],
      ["SHAP", "SHAP_Top特征.csv"],
    ],
  },
  {
    output: path.join(root, "docs", "数据来源说明.xlsx"),
    sheets: [
      ["候选数据源", path.join(root, "data", "external", "candidate_external_sources.csv")],
      ["字段字典", path.join(root, "data", "data_dictionary", "主数据字段字典.csv")],
    ],
  },
  {
    output: path.join(tables, "模型性能对比表.xlsx"),
    sheets: [
      ["双模型对比", "双模型性能对比.csv"],
      ["模型A排行榜", "模型A排行榜.csv"],
      ["模型B排行榜", "模型B排行榜.csv"],
      ["模型A校准", "模型A概率校准比较.csv"],
      ["模型B校准", "模型B概率校准比较.csv"],
    ],
  },
  { output: path.join(tables, "异常地块清单.xlsx"), sheets: [["异常地块", "异常地块清单.csv"]] },
];

function colLetter(n) {
  let s = "";
  while (n > 0) { n--; s = String.fromCharCode(65 + (n % 26)) + s; n = Math.floor(n / 26); }
  return s;
}

async function build(spec) {
  const wb = Workbook.create();
  for (const [sheetName, sourceName] of spec.sheets) {
    const source = path.isAbsolute(sourceName) ? sourceName : path.join(tables, sourceName);
    const csv = await fs.readFile(source, "utf8");
    await wb.fromCSV(csv, { sheetName });
    const sheet = wb.worksheets.getItem(sheetName);
    sheet.showGridLines = false;
    sheet.freezePanes.freezeRows(1);
    const used = sheet.getUsedRange();
    const values = used.values;
    const rows = values.length;
    const cols = Math.max(...values.map(r => r.length));
    const lastCol = colLetter(cols);
    sheet.getRange(`A1:${lastCol}1`).format = {
      fill: "#1F6B4F",
      font: { bold: true, color: "#FFFFFF", size: 10 },
      verticalAlignment: "center",
      horizontalAlignment: "center",
      wrapText: true,
      borders: { preset: "outside", style: "thin", color: "#174D3B" },
      rowHeight: 30,
    };
    if (rows > 1) {
      sheet.getRange(`A2:${lastCol}${rows}`).format = {
        font: { color: "#23372E", size: 9 },
        verticalAlignment: "center",
        wrapText: true,
        borders: { insideHorizontal: { style: "thin", color: "#E2E9E4" } },
      };
    }
    for (let c = 0; c < cols; c++) {
      const letter = colLetter(c + 1);
      const header = String(values[0]?.[c] ?? "");
      let maxLen = header.length;
      for (let r = 1; r < Math.min(rows, 80); r++) maxLen = Math.max(maxLen, String(values[r]?.[c] ?? "").length);
      const narrative = /说明|解释|依据|字段|网址|来源|规则|建议|措施|原因|触发/.test(header);
      const width = narrative ? Math.min(42, Math.max(18, maxLen * 1.2)) : Math.min(18, Math.max(10, maxLen * 1.15));
      sheet.getRange(`${letter}1:${letter}${rows}`).format.columnWidth = width;
    }
    const headerRow = values[0].map(String);
    for (const label of ["风险等级", "最终风险等级", "模型A风险", "模型B风险", "判断"]) {
      const idx = headerRow.indexOf(label);
      if (idx >= 0 && rows > 1) {
        const letter = colLetter(idx + 1);
        const range = sheet.getRange(`${letter}2:${letter}${rows}`);
        range.conditionalFormats.add("containsText", { text: "高", format: { fill: "#F8D8D4", font: { color: "#9B2F25", bold: true } } });
        range.conditionalFormats.add("containsText", { text: "中", format: { fill: "#FFF0C7", font: { color: "#7A5A00", bold: true } } });
        range.conditionalFormats.add("containsText", { text: "低", format: { fill: "#DDEEE4", font: { color: "#1F6B4F", bold: true } } });
      }
    }
    const preview = await wb.render({ sheetName, autoCrop: "all", scale: 1, format: "png" });
    await fs.writeFile(path.join(qaDir, `${path.basename(spec.output, ".xlsx")}_${sheetName}.png`), new Uint8Array(await preview.arrayBuffer()));
  }
  const scan = await wb.inspect({ kind: "match", searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A", options: { useRegex: true, maxResults: 100 }, summary: "formula error scan" });
  if (scan.ndjson && /#REF!|#DIV\/0!|#VALUE!|#NAME\?|#N\/A/.test(scan.ndjson)) throw new Error(`Formula error in ${spec.output}: ${scan.ndjson}`);
  const out = await SpreadsheetFile.exportXlsx(wb);
  await out.save(spec.output);
}

for (const spec of specs) await build(spec);
console.log(JSON.stringify(specs.map(s => s.output), null, 2));
