"""Blindly screen candidate literature with an OpenAI-compatible chat model."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import os
import re
from pathlib import Path

import httpx


def parse_decision(text: str) -> tuple[str, str]:
    cleaned = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.IGNORECASE).strip()
    try:
        payload = json.loads(cleaned)
        raw = str(payload.get("decision", "")).lower()
        reason = str(payload.get("reason", ""))
    except json.JSONDecodeError:
        raw, reason = cleaned.lower(), cleaned[:500]
    if raw in {"include", "included", "纳入"}:
        decision = "included"
    elif raw in {"exclude", "excluded", "排除"}:
        decision = "excluded"
    else:
        raise ValueError(f"模型未返回合法 decision: {raw[:100]}")
    return decision, reason


async def main_async(args: argparse.Namespace) -> None:
    api_key = args.api_key or os.getenv("LLM_API_KEY") or os.getenv("DASHSCOPE_API_KEY")
    if not api_key:
        raise SystemExit("缺少模型密钥：请设置 DASHSCOPE_API_KEY，或传入 --api-key")
    with Path(args.input).open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if row.get("work_id", "").strip() and row.get("title", "").strip()]
    criteria = Path(args.criteria).read_text(encoding="utf-8") if Path(args.criteria).exists() else args.criteria
    semaphore = asyncio.Semaphore(args.concurrency)
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=args.timeout, headers=headers) as client:
        async def classify(row: dict[str, str]) -> dict[str, str]:
            prompt = (
                "你是系统综述文献筛选员。仅依据给定纳排标准、标题与摘要判断。"
                "输出严格 JSON：{\"decision\":\"included 或 excluded\",\"reason\":\"简短理由\"}。\n"
                f"纳排标准：\n{criteria}\n\n标题：{row['title']}\n摘要：{row.get('abstract', '')}"
            )
            body = {"model": args.model, "temperature": 0, "messages": [{"role": "user", "content": prompt}]}
            async with semaphore:
                response = await client.post(f"{args.base_url.rstrip('/')}/chat/completions", json=body)
            response.raise_for_status()
            text = response.json()["choices"][0]["message"]["content"]
            decision, reason = parse_decision(text)
            return {"work_id": row["work_id"], "predicted_label": decision, "reason": reason}

        results = await asyncio.gather(*(classify(row) for row in rows), return_exceptions=True)

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8") as handle:
        for row, result in zip(rows, results):
            if isinstance(result, Exception):
                payload = {"work_id": row["work_id"], "predicted_label": "", "error": f"{type(result).__name__}: {result}"}
            else:
                payload = result
            handle.write(json.dumps(payload, ensure_ascii=False) + "\n")
    print(f"generated {len(results)} predictions: {output.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description="对候选文献做盲筛并输出系统预测")
    parser.add_argument("--input", required=True, help="筛选标注 CSV；程序不会读取人工标签")
    parser.add_argument("--criteria", required=True, help="纳排标准文本或文本文件路径")
    parser.add_argument("--base-url", default=os.getenv("LLM_BASE_URL", "https://dashscope.aliyuncs.com/compatible-mode/v1"))
    parser.add_argument("--model", default=os.getenv("LLM_MODEL", "qwen-plus"))
    parser.add_argument("--api-key", default="")
    parser.add_argument("--concurrency", type=int, default=5)
    parser.add_argument("--timeout", type=float, default=90.0)
    parser.add_argument("--output", default="reports/screening_predictions.jsonl")
    asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    main()
