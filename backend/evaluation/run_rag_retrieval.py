"""Collect ranked RAG predictions from the running DeepResearch backend."""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import sys
import time
from pathlib import Path
from typing import Any

import httpx


def split_names(value: str) -> list[str]:
    text = value or ""
    for separator in (";", "，", ","):
        text = text.replace(separator, "|")
    return [item.strip() for item in text.split("|") if item.strip()]


def extract_items(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, dict):
        candidates = payload.get("data", payload)
        if isinstance(candidates, dict):
            candidates = candidates.get("items") or candidates.get("results") or candidates.get("documents") or []
    else:
        candidates = payload
    if not isinstance(candidates, list):
        return []
    items: list[dict[str, Any]] = []
    for item in candidates:
        if not isinstance(item, dict):
            continue
        metadata = item.get("metadata") if isinstance(item.get("metadata"), dict) else {}
        items.append({
            "chunk_id": str(item.get("chunk_id") or item.get("id") or metadata.get("chunk_id") or ""),
            "doc_id": str(item.get("doc_id") or item.get("document_id") or metadata.get("doc_id") or ""),
            "score": item.get("score") or item.get("similarity") or 0,
        })
    return items


async def main_async(args: argparse.Namespace) -> None:
    if args.mode == "direct":
        run_direct(args)
        return
    headers = {"Authorization": f"Bearer {args.token}"} if args.token else {}
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, str]]
    with Path(args.gold).open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))

    completed = 0
    async with httpx.AsyncClient(timeout=args.timeout, headers=headers) as client, output.open("w", encoding="utf-8") as handle:
        for row in rows:
            if not row.get("question", "").strip():
                continue
            request_body = {
                "query": row["question"].strip(),
                "knowledge_base_names": split_names(row.get("knowledge_base_names", "")),
                "top_k": args.top_k,
            }
            started = time.perf_counter()
            try:
                response = await client.post(args.url, json=request_body)
                response.raise_for_status()
                ranked_items = extract_items(response.json())
                record = {
                    "question_id": row["question_id"],
                    "ranked_items": ranked_items,
                    "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                }
            except Exception as exc:
                record = {
                    "question_id": row["question_id"], "ranked_items": [],
                    "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                    "error": f"{type(exc).__name__}: {exc}",
                }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            completed += 1
    print(f"collected {completed} predictions: {output.resolve()}")


def run_direct(args: argparse.Namespace) -> None:
    """Query Milvus directly through the project's embedding and vector services."""
    app_dir = Path(__file__).resolve().parents[1] / "app"
    sys.path.insert(0, str(app_dir))
    from service.embedding_service import generate_embedding
    from service.milvus_service import get_milvus_service

    with Path(args.gold).open("r", encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    milvus = get_milvus_service()
    completed = 0
    with output.open("w", encoding="utf-8") as handle:
        for row in rows:
            question = row.get("question", "").strip()
            if not question:
                continue
            started = time.perf_counter()
            try:
                embeddings = generate_embedding([question])
                vector = embeddings[0]
                merged: dict[str, dict[str, Any]] = {}
                for kb_name in split_names(row.get("knowledge_base_names", "")):
                    collection = f"kb_{kb_name}".lower().replace(" ", "_")
                    for item in milvus.search(collection, vector, args.top_k):
                        chunk_id = str(item.get("id") or "")
                        key = chunk_id or f"{item.get('doc_id')}:{item.get('chunk_index')}"
                        previous = merged.get(key)
                        if previous is None or float(item.get("score", 0)) > float(previous.get("score", 0)):
                            merged[key] = {
                                "chunk_id": chunk_id,
                                "doc_id": str(item.get("doc_id") or ""),
                                "score": float(item.get("score", 0)),
                            }
                ranked = sorted(merged.values(), key=lambda item: item["score"], reverse=True)[: args.top_k]
                record = {"question_id": row["question_id"], "ranked_items": ranked,
                          "latency_ms": round((time.perf_counter() - started) * 1000, 3)}
            except Exception as exc:
                record = {"question_id": row["question_id"], "ranked_items": [],
                          "latency_ms": round((time.perf_counter() - started) * 1000, 3),
                          "error": f"{type(exc).__name__}: {exc}"}
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            completed += 1
    print(f"collected {completed} predictions: {output.resolve()}")


def main() -> None:
    parser = argparse.ArgumentParser(description="调用本地 RAG 接口并保存排序结果")
    parser.add_argument("--gold", required=True)
    parser.add_argument("--mode", choices=["direct", "http"], default="direct")
    parser.add_argument("--url", default="http://127.0.0.1:8000/literature/rag/search")
    parser.add_argument("--token", default="")
    parser.add_argument("--top-k", type=int, default=10)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--output", default="reports/rag_predictions.jsonl")
    args = parser.parse_args()
    asyncio.run(main_async(args))


if __name__ == "__main__":
    main()
