"""Generate blank human-annotation templates without external dependencies."""

from __future__ import annotations

import csv
from pathlib import Path


ROOT = Path(__file__).resolve().parent
TEMPLATE_DIR = ROOT / "templates"


def write_template(filename: str, fields: list[str], id_field: str, prefix: str, count: int) -> None:
    TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
    target = TEMPLATE_DIR / filename
    with target.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for index in range(1, count + 1):
            row = {field: "" for field in fields}
            row[id_field] = f"{prefix}-{index:03d}"
            writer.writerow(row)
    print(f"generated: {target} ({count} rows)")


def main() -> None:
    write_template(
        "rag_questions.csv",
        ["question_id", "question", "knowledge_base_names", "relevant_doc_ids", "relevant_chunk_ids", "notes"],
        "question_id", "rag", 100,
    )
    write_template(
        "screening_annotations.csv",
        ["project_id", "work_id", "title", "abstract", "annotator_a", "reason_a", "annotator_b", "reason_b", "adjudicated_label", "adjudicated_reason"],
        "work_id", "work", 200,
    )
    write_template(
        "citation_support_annotations.csv",
        ["claim_id", "claim", "citation_id", "evidence", "page", "annotator_a", "annotator_b", "adjudicated_label", "notes"],
        "claim_id", "claim", 100,
    )


if __name__ == "__main__":
    main()
