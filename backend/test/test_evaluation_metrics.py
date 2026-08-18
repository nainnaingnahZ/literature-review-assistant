from pathlib import Path
import sys


EVALUATION_DIR = Path(__file__).resolve().parents[1] / "evaluation"
sys.path.insert(0, str(EVALUATION_DIR))

from metrics import (  # noqa: E402
    evaluate_citation_rows,
    evaluate_rag_rows,
    evaluate_screening_rows,
    percentile,
)
from run_screening_predictions import parse_decision  # noqa: E402


def test_rag_hit_rate_and_mrr():
    gold = [
        {"question_id": "q1", "relevant_chunk_ids": "c1", "relevant_doc_ids": ""},
        {"question_id": "q2", "relevant_chunk_ids": "c2", "relevant_doc_ids": ""},
    ]
    predictions = [
        {"question_id": "q1", "ranked_items": [{"chunk_id": "x"}, {"chunk_id": "c1"}]},
        {"question_id": "q2", "ranked_items": [{"chunk_id": "c2"}]},
    ]
    result = evaluate_rag_rows(gold, predictions)
    assert result["hit_rate_at_1"] == 0.5
    assert result["hit_rate_at_3"] == 1.0
    assert result["mrr"] == 0.75


def test_screening_precision_recall_f1():
    annotations = [
        {"work_id": "1", "adjudicated_label": "included", "annotator_a": "included", "annotator_b": "included"},
        {"work_id": "2", "adjudicated_label": "included", "annotator_a": "included", "annotator_b": "excluded"},
        {"work_id": "3", "adjudicated_label": "excluded", "annotator_a": "excluded", "annotator_b": "excluded"},
        {"work_id": "4", "adjudicated_label": "excluded", "annotator_a": "excluded", "annotator_b": "excluded"},
    ]
    predictions = [
        {"work_id": "1", "predicted_label": "included"},
        {"work_id": "2", "predicted_label": "excluded"},
        {"work_id": "3", "predicted_label": "included"},
        {"work_id": "4", "predicted_label": "excluded"},
    ]
    result = evaluate_screening_rows(annotations, predictions)
    assert result["precision"] == 0.5
    assert result["recall"] == 0.5
    assert result["f1"] == 0.5
    assert result["accuracy"] == 0.5


def test_citation_support_rates():
    rows = [
        {"claim_id": "1", "citation_id": "r1", "adjudicated_label": "supported"},
        {"claim_id": "2", "citation_id": "r2", "adjudicated_label": "partial"},
        {"claim_id": "3", "citation_id": "r3", "adjudicated_label": "unsupported"},
        {"claim_id": "4", "citation_id": "r4", "adjudicated_label": "contradicted"},
    ]
    result = evaluate_citation_rows(rows)
    assert result["strict_support_rate"] == 0.25
    assert result["broad_support_rate"] == 0.5
    assert result["contradiction_rate"] == 0.25


def test_percentile_uses_nearest_rank():
    assert percentile([1, 2, 3, 4, 5], 95) == 5


def test_screening_response_parser_does_not_silently_exclude_invalid_output():
    assert parse_decision('{"decision":"included","reason":"相关"}')[0] == "included"
    try:
        parse_decision("无法判断")
        assert False, "invalid model output should fail"
    except ValueError:
        pass
