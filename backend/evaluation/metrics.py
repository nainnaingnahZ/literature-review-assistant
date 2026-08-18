"""Pure-Python evaluation metrics used by the DeepResearch test harness."""

from __future__ import annotations

import csv
import json
import math
from collections import Counter
from pathlib import Path
from typing import Any, Iterable, Sequence


POSITIVE_LABELS = {"include", "included", "yes", "1", "true", "纳入"}
NEGATIVE_LABELS = {"exclude", "excluded", "no", "0", "false", "排除"}
SUPPORT_LABELS = {"supported", "partial", "unsupported", "contradicted"}


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with Path(path).open("r", encoding="utf-8-sig") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_number} 不是合法 JSON: {exc}") from exc
    return rows


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_json(path: str | Path, payload: Any) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def split_ids(value: Any) -> set[str]:
    if value is None:
        return set()
    if isinstance(value, (list, tuple, set)):
        return {str(item).strip() for item in value if str(item).strip()}
    text = str(value).strip()
    if not text:
        return set()
    for separator in ("|", ";", "，", ","):
        text = text.replace(separator, "|")
    return {item.strip() for item in text.split("|") if item.strip()}


def normalize_binary_label(value: Any) -> str | None:
    label = str(value or "").strip().lower()
    if label in POSITIVE_LABELS:
        return "included"
    if label in NEGATIVE_LABELS:
        return "excluded"
    return None


def percentile(values: Sequence[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(float(value) for value in values)
    rank = max(1, math.ceil((p / 100.0) * len(ordered)))
    return ordered[rank - 1]


def _round_metrics(payload: dict[str, Any]) -> dict[str, Any]:
    for key, value in list(payload.items()):
        if isinstance(value, float):
            payload[key] = round(value, 6)
        elif isinstance(value, dict):
            payload[key] = _round_metrics(value)
    return payload


def evaluate_rag_rows(
    gold_rows: Iterable[dict[str, Any]],
    prediction_rows: Iterable[dict[str, Any]],
    cutoffs: Sequence[int] = (1, 3, 5, 10),
) -> dict[str, Any]:
    gold_by_id = {str(row.get("question_id", "")).strip(): row for row in gold_rows}
    pred_by_id = {str(row.get("question_id", "")).strip(): row for row in prediction_rows}
    usable = [qid for qid, row in gold_by_id.items() if qid and (
        split_ids(row.get("relevant_chunk_ids")) or split_ids(row.get("relevant_doc_ids"))
    )]
    if not usable:
        raise ValueError("没有可评测的 RAG 样本：请填写 question_id 和至少一个相关文档/分块 ID")

    hits = {int(k): 0 for k in cutoffs}
    reciprocal_ranks: list[float] = []
    latencies: list[float] = []
    missing_predictions: list[str] = []

    for question_id in usable:
        gold = gold_by_id[question_id]
        prediction = pred_by_id.get(question_id)
        if prediction is None:
            missing_predictions.append(question_id)
            ranked_items: list[dict[str, Any]] = []
        else:
            ranked_items = prediction.get("ranked_items") or []
            if prediction.get("latency_ms") is not None:
                latencies.append(float(prediction["latency_ms"]))

        gold_chunks = split_ids(gold.get("relevant_chunk_ids"))
        gold_docs = split_ids(gold.get("relevant_doc_ids"))
        first_rank: int | None = None
        relevant_flags: list[bool] = []
        for item in ranked_items:
            chunk_id = str(item.get("chunk_id", "")).strip()
            doc_id = str(item.get("doc_id", "")).strip()
            relevant = bool((chunk_id and chunk_id in gold_chunks) or (doc_id and doc_id in gold_docs))
            relevant_flags.append(relevant)
            if relevant and first_rank is None:
                first_rank = len(relevant_flags)

        for cutoff in hits:
            hits[cutoff] += int(any(relevant_flags[:cutoff]))
        reciprocal_ranks.append(1.0 / first_rank if first_rank else 0.0)

    count = len(usable)
    result: dict[str, Any] = {
        "sample_count": count,
        "prediction_coverage": (count - len(missing_predictions)) / count,
        "mrr": sum(reciprocal_ranks) / count,
        "missing_prediction_count": len(missing_predictions),
        "missing_question_ids": missing_predictions,
    }
    for cutoff, hit_count in hits.items():
        result[f"hit_rate_at_{cutoff}"] = hit_count / count
    if latencies:
        result["latency_ms"] = {
            "average": sum(latencies) / len(latencies),
            "p95": percentile(latencies, 95),
            "max": max(latencies),
        }
    return _round_metrics(result)


def binary_classification_metrics(gold: Sequence[str], predicted: Sequence[str]) -> dict[str, Any]:
    if len(gold) != len(predicted):
        raise ValueError("gold 与 predicted 数量不一致")
    tp = sum(g == "included" and p == "included" for g, p in zip(gold, predicted))
    fp = sum(g == "excluded" and p == "included" for g, p in zip(gold, predicted))
    fn = sum(g == "included" and p == "excluded" for g, p in zip(gold, predicted))
    tn = sum(g == "excluded" and p == "excluded" for g, p in zip(gold, predicted))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    accuracy = (tp + tn) / len(gold) if gold else 0.0
    return _round_metrics({
        "sample_count": len(gold), "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision, "recall": recall, "f1": f1, "accuracy": accuracy,
    })


def cohens_kappa(labels_a: Sequence[str], labels_b: Sequence[str]) -> float | None:
    pairs = [(a, b) for a, b in zip(labels_a, labels_b) if a and b]
    if not pairs:
        return None
    observed = sum(a == b for a, b in pairs) / len(pairs)
    counts_a, counts_b = Counter(a for a, _ in pairs), Counter(b for _, b in pairs)
    all_labels = set(counts_a) | set(counts_b)
    expected = sum((counts_a[label] / len(pairs)) * (counts_b[label] / len(pairs)) for label in all_labels)
    if expected == 1.0:
        return 1.0
    return round((observed - expected) / (1.0 - expected), 6)


def evaluate_screening_rows(
    annotation_rows: Iterable[dict[str, Any]], prediction_rows: Iterable[dict[str, Any]]
) -> dict[str, Any]:
    predictions = {str(row.get("work_id", "")).strip(): row for row in prediction_rows}
    gold: list[str] = []
    predicted: list[str] = []
    labels_a: list[str] = []
    labels_b: list[str] = []
    missing: list[str] = []
    annotated_count = 0

    for row in annotation_rows:
        work_id = str(row.get("work_id", "")).strip()
        final_label = normalize_binary_label(row.get("adjudicated_label"))
        label_a = normalize_binary_label(row.get("annotator_a")) or ""
        label_b = normalize_binary_label(row.get("annotator_b")) or ""
        if label_a and label_b:
            labels_a.append(label_a)
            labels_b.append(label_b)
        if not work_id or not final_label:
            continue
        annotated_count += 1
        prediction = predictions.get(work_id)
        predicted_label = normalize_binary_label((prediction or {}).get("predicted_label"))
        if not predicted_label:
            missing.append(work_id)
            continue
        gold.append(final_label)
        predicted.append(predicted_label)

    if not annotated_count:
        raise ValueError("没有已裁决的筛选样本：请填写 work_id 和 adjudicated_label")
    metrics = binary_classification_metrics(gold, predicted) if gold else {
        "sample_count": 0, "tp": 0, "fp": 0, "fn": 0, "tn": 0,
        "precision": 0.0, "recall": 0.0, "f1": 0.0, "accuracy": 0.0,
    }
    metrics.update({
        "annotated_count": annotated_count,
        "prediction_coverage": len(gold) / annotated_count,
        "missing_prediction_count": len(missing),
        "missing_work_ids": missing,
        "inter_annotator_kappa": cohens_kappa(labels_a, labels_b),
        "double_annotated_count": len(labels_a),
    })
    return _round_metrics(metrics)


def evaluate_citation_rows(rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
    valid_rows: list[dict[str, Any]] = []
    labels_a: list[str] = []
    labels_b: list[str] = []
    for row in rows:
        claim_id = str(row.get("claim_id", "")).strip()
        label = str(row.get("adjudicated_label", "")).strip().lower()
        if claim_id and label in SUPPORT_LABELS:
            valid_rows.append(row)
        label_a = str(row.get("annotator_a", "")).strip().lower()
        label_b = str(row.get("annotator_b", "")).strip().lower()
        if label_a in SUPPORT_LABELS and label_b in SUPPORT_LABELS:
            labels_a.append(label_a)
            labels_b.append(label_b)
    if not valid_rows:
        raise ValueError("没有已裁决的引用样本：adjudicated_label 应为 supported/partial/unsupported/contradicted")

    counts = Counter(str(row["adjudicated_label"]).strip().lower() for row in valid_rows)
    total = len(valid_rows)
    citation_ids = [str(row.get("citation_id", "")).strip() for row in valid_rows]
    result = {
        "sample_count": total,
        "strict_support_rate": counts["supported"] / total,
        "broad_support_rate": (counts["supported"] + counts["partial"]) / total,
        "partial_support_rate": counts["partial"] / total,
        "unsupported_rate": counts["unsupported"] / total,
        "contradiction_rate": counts["contradicted"] / total,
        "citation_presence_rate": sum(bool(item) for item in citation_ids) / total,
        "label_counts": dict(counts),
        "inter_annotator_kappa": cohens_kappa(labels_a, labels_b),
        "double_annotated_count": len(labels_a),
    }
    return _round_metrics(result)
