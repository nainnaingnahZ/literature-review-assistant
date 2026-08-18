"""CLI for RAG, literature-screening, and citation-support evaluation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from metrics import (
    evaluate_citation_rows,
    evaluate_rag_rows,
    evaluate_screening_rows,
    read_csv,
    read_jsonl,
    write_json,
)


def _markdown_section(title: str, metrics: dict[str, Any]) -> str:
    lines = [f"## {title}", "", "| 指标 | 结果 |", "|---|---:|"]
    for key, value in metrics.items():
        if isinstance(value, (list, dict)):
            rendered = json.dumps(value, ensure_ascii=False)
        elif isinstance(value, float):
            rendered = f"{value:.4f}"
        elif value is None:
            rendered = "N/A"
        else:
            rendered = str(value)
        lines.append(f"| {key} | {rendered} |")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="DeepResearch 可复现评测工具")
    parser.add_argument("--rag-gold", help="RAG 人工标注 CSV")
    parser.add_argument("--rag-predictions", help="RAG 检索结果 JSONL")
    parser.add_argument("--screening-gold", help="文献筛选人工标注 CSV")
    parser.add_argument("--screening-predictions", help="文献筛选预测 JSONL")
    parser.add_argument("--citation-gold", help="引用支持度人工标注 CSV")
    parser.add_argument("--output", default="reports/evaluation_report.json", help="JSON 报告路径")
    parser.add_argument("--markdown-output", default="reports/evaluation_report.md", help="Markdown 报告路径")
    return parser


def main() -> None:
    args = build_parser().parse_args()
    report: dict[str, Any] = {}
    if args.rag_gold or args.rag_predictions:
        if not (args.rag_gold and args.rag_predictions):
            raise SystemExit("RAG 评测必须同时提供 --rag-gold 和 --rag-predictions")
        report["rag"] = evaluate_rag_rows(read_csv(args.rag_gold), read_jsonl(args.rag_predictions))
    if args.screening_gold or args.screening_predictions:
        if not (args.screening_gold and args.screening_predictions):
            raise SystemExit("筛选评测必须同时提供 --screening-gold 和 --screening-predictions")
        report["screening"] = evaluate_screening_rows(
            read_csv(args.screening_gold), read_jsonl(args.screening_predictions)
        )
    if args.citation_gold:
        report["citation_support"] = evaluate_citation_rows(read_csv(args.citation_gold))
    if not report:
        raise SystemExit("至少提供一组评测输入；使用 --help 查看参数")

    write_json(args.output, report)
    markdown = ["# DeepResearch 评测报告", ""]
    titles = {"rag": "RAG 检索", "screening": "候选文献筛选", "citation_support": "引用支持度"}
    for name, metrics in report.items():
        markdown.extend([_markdown_section(titles[name], metrics), ""])
    markdown_target = Path(args.markdown_output)
    markdown_target.parent.mkdir(parents=True, exist_ok=True)
    markdown_target.write_text("\n".join(markdown), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f"JSON report: {Path(args.output).resolve()}")
    print(f"Markdown report: {markdown_target.resolve()}")


if __name__ == "__main__":
    main()
