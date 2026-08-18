"""Deterministic citation validation and bibliography rendering."""

from __future__ import annotations

import re
from typing import Any, Dict, Iterable, List


def citation_key(work: Dict[str, Any], index: int) -> str:
    authors = work.get("authors") or []
    family = re.sub(r"\W+", "", str(authors[0]).split()[-1]) if authors else "Anon"
    return f"{family}{work.get('year') or 'nd'}_{index}"


def render_reference(work: Dict[str, Any], style: str = "gbt7714", index: int = 1) -> str:
    authors = work.get("authors") or ["佚名"]
    author_text = ", ".join(authors[:6]) + (", et al." if len(authors) > 6 else "")
    title = work.get("title") or "Untitled"
    year = work.get("year") or "n.d."
    venue = work.get("venue") or ""
    doi = work.get("doi") or ""
    suffix = f" https://doi.org/{doi}" if doi else (f" {work.get('url')}" if work.get("url") else "")
    if style == "apa":
        return f"{author_text}. ({year}). {title}. {venue}.{suffix}".strip()
    if style in {"ieee", "vancouver"}:
        return f"[{index}] {author_text}, “{title},” {venue}, {year}.{suffix}".strip()
    return f"[{index}] {author_text}. {title}[J]. {venue}, {year}.{suffix}".strip()


def build_references(search_results: Iterable[Dict[str, Any]], style: str = "gbt7714") -> List[Dict[str, Any]]:
    references = []
    seen = set()
    for result in search_results:
        work = result.get("scholarly") or {}
        if not work:
            continue
        identity = (work.get("doi") or work.get("source_id") or work.get("title", "")).casefold()
        if not identity or identity in seen or work.get("is_retracted"):
            continue
        seen.add(identity)
        idx = len(references) + 1
        references.append({
            "id": idx,
            "citation_key": citation_key(work, idx),
            "title": work.get("title", ""),
            "author": ", ".join(work.get("authors") or []),
            "year": work.get("year"),
            "doi": work.get("doi", ""),
            "url": work.get("url", ""),
            "source": work.get("source", "academic"),
            "formatted": render_reference(work, style, idx),
            "verified": bool(work.get("doi") or work.get("source_id")),
            "work": work,
        })
    return references


def export_bibtex(references: Iterable[Dict[str, Any]]) -> str:
    entries = []
    for ref in references:
        work = ref.get("work") or {}
        key = ref.get("citation_key", f"ref{ref.get('id', 1)}")
        authors = " and ".join(work.get("authors") or [])
        entries.append("\n".join([
            f"@article{{{key},", f"  title = {{{work.get('title', '')}}},",
            f"  author = {{{authors}}},", f"  year = {{{work.get('year') or ''}}},",
            f"  journal = {{{work.get('venue', '')}}},", f"  doi = {{{work.get('doi', '')}}}", "}",
        ]))
    return "\n\n".join(entries)


def export_ris(references: Iterable[Dict[str, Any]]) -> str:
    entries = []
    for ref in references:
        work = ref.get("work") or ref
        lines = ["TY  - JOUR", f"TI  - {work.get('title', '')}"]
        lines.extend(f"AU  - {author}" for author in work.get("authors", []))
        if work.get("year"):
            lines.append(f"PY  - {work['year']}")
        if work.get("venue"):
            lines.append(f"JO  - {work['venue']}")
        if work.get("doi"):
            lines.append(f"DO  - {work['doi']}")
        if work.get("url"):
            lines.append(f"UR  - {work['url']}")
        lines.append("ER  - ")
        entries.append("\n".join(lines))
    return "\n\n".join(entries)


def export_csl_json(references: Iterable[Dict[str, Any]]) -> List[Dict[str, Any]]:
    output = []
    for ref in references:
        work = ref.get("work") or ref
        output.append({
            "id": ref.get("citation_key") or work.get("doi") or str(ref.get("id", "")),
            "type": "article-journal",
            "title": work.get("title", ""),
            "author": [{"literal": author} for author in work.get("authors", [])],
            "issued": {"date-parts": [[work.get("year")]]} if work.get("year") else {},
            "container-title": work.get("venue", ""),
            "DOI": work.get("doi", ""),
            "URL": work.get("url", ""),
        })
    return output


def validate_report_citations(report: str, references: Iterable[Dict[str, Any]]) -> Dict[str, Any]:
    references = list(references)
    valid_ids = {int(ref.get("id")) for ref in references if str(ref.get("id", "")).isdigit()}
    cited_ids = {int(value) for value in re.findall(r"\[(\d+)\]", report or "")}
    return {
        "valid": cited_ids.issubset(valid_ids),
        "cited_ids": sorted(cited_ids),
        "invalid_ids": sorted(cited_ids - valid_ids),
        "uncited_reference_ids": sorted(valid_ids - cited_ids),
        "verified_references": sum(1 for ref in references if ref.get("verified")),
        "total_references": len(references),
    }
