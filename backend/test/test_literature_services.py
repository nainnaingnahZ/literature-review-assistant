"""Offline tests for scholarly normalization and deterministic citations."""

import importlib.util
import sys
from pathlib import Path


def load_module(name: str, filename: str):
    path = Path(__file__).resolve().parents[1] / "app" / "service" / filename
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


academic = load_module("academic_search_service_test", "academic_search_service.py")
citation = load_module("citation_service_test", "citation_service.py")
AcademicSearchService = academic.AcademicSearchService
ScholarlyRecord = academic.ScholarlyRecord
build_references = citation.build_references
export_bibtex = citation.export_bibtex
export_ris = citation.export_ris
validate_report_citations = citation.validate_report_citations


def test_deduplicate_merges_same_doi_and_keeps_richer_metadata():
    short = ScholarlyRecord(title="A Study", authors=["Li Ming"], year=2024, doi="https://doi.org/10.1/ABC", source="Crossref")
    rich = ScholarlyRecord(title="A Study", authors=["Li Ming"], year=2024, doi="10.1/abc", abstract="A longer abstract", cited_by_count=12, source="OpenAlex")
    records = AcademicSearchService.deduplicate([short, rich])
    assert len(records) == 1
    assert records[0].abstract == "A longer abstract"
    assert records[0].cited_by_count == 12


def test_retracted_work_is_not_added_to_references():
    results = [ScholarlyRecord(title="Retracted", doi="10.1/x", source="OpenAlex", is_retracted=True).to_search_result()]
    assert build_references(results) == []


def test_citation_audit_and_bibtex_export():
    result = ScholarlyRecord(title="Reliable Work", authors=["Zhang San"], year=2023, doi="10.1/reliable", venue="Journal", source="Crossref").to_search_result()
    references = build_references([result], "apa")
    audit = validate_report_citations("已有研究支持该观点[1]，但[2]不存在。", references)
    assert audit["valid"] is False
    assert audit["invalid_ids"] == [2]
    assert "@article" in export_bibtex(references)
    assert "TY  - JOUR" in export_ris(references)
