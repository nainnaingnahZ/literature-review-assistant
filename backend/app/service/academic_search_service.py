"""Academic literature search adapters and normalized scholarly records."""

from __future__ import annotations

import asyncio
import os
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict, field
from typing import Any, Dict, Iterable, List, Optional

import httpx


def _text(value: Any) -> str:
    if isinstance(value, list):
        return " ".join(str(v) for v in value if v)
    return str(value or "").strip()


def _doi(value: Any) -> str:
    value = _text(value).lower()
    value = re.sub(r"^https?://(dx\.)?doi\.org/", "", value)
    return value.removeprefix("doi:").strip()


@dataclass
class ScholarlyRecord:
    title: str
    authors: List[str] = field(default_factory=list)
    year: Optional[int] = None
    venue: str = ""
    abstract: str = ""
    doi: str = ""
    url: str = ""
    source: str = ""
    source_id: str = ""
    work_type: str = "article"
    language: str = ""
    cited_by_count: int = 0
    is_open_access: Optional[bool] = None
    is_retracted: bool = False
    peer_reviewed: Optional[bool] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def canonical_key(self) -> str:
        if self.doi:
            return f"doi:{_doi(self.doi)}"
        normalized = re.sub(r"\W+", "", self.title.casefold())
        author = re.sub(r"\W+", "", (self.authors[0] if self.authors else "").casefold())
        return f"title:{normalized}:{author}:{self.year or ''}"

    def to_search_result(self) -> Dict[str, Any]:
        data = asdict(self)
        return {
            "url": self.url or (f"https://doi.org/{self.doi}" if self.doi else ""),
            "title": self.title,
            "summary": self.abstract,
            "snippet": self.abstract[:500],
            "site_name": self.source,
            "date": str(self.year or ""),
            "is_academic": True,
            "scholarly": data,
        }


class AcademicSearchService:
    """Fan-out search across open scholarly APIs with normalization and DOI dedupe."""

    SUPPORTED = {"openalex", "crossref", "arxiv", "pubmed"}

    def __init__(self, timeout: float = 20.0):
        self.timeout = timeout
        self.mailto = os.getenv("ACADEMIC_API_EMAIL", "")
        self.openalex_key = os.getenv("OPENALEX_API_KEY", "")
        self.ncbi_key = os.getenv("NCBI_API_KEY", "")

    async def search(
        self,
        query: str,
        sources: Iterable[str],
        limit_per_source: int = 8,
        year_from: Optional[int] = None,
        year_to: Optional[int] = None,
        languages: Optional[List[str]] = None,
    ) -> List[Dict[str, Any]]:
        requested = [s.lower() for s in sources if s.lower() in self.SUPPORTED]
        tasks = [self._search_one(s, query, limit_per_source, year_from, year_to) for s in requested]
        batches = await asyncio.gather(*tasks, return_exceptions=True)
        records: List[ScholarlyRecord] = []
        for batch in batches:
            if isinstance(batch, list):
                records.extend(batch)
        deduped = self.deduplicate(records)
        if languages:
            allowed = {lang.lower() for lang in languages}
            deduped = [r for r in deduped if not r.language or r.language.lower() in allowed]
        return [r.to_search_result() for r in deduped]

    async def _search_one(self, source: str, query: str, limit: int, year_from: int | None, year_to: int | None):
        return await getattr(self, f"_search_{source}")(query, limit, year_from, year_to)

    async def _search_openalex(self, query: str, limit: int, year_from: int | None, year_to: int | None):
        filters = []
        if year_from:
            filters.append(f"from_publication_date:{year_from}-01-01")
        if year_to:
            filters.append(f"to_publication_date:{year_to}-12-31")
        params: Dict[str, Any] = {"search": query, "per_page": min(limit, 100), "sort": "relevance_score:desc"}
        if filters:
            params["filter"] = ",".join(filters)
        if self.openalex_key:
            params["api_key"] = self.openalex_key
        if self.mailto:
            params["mailto"] = self.mailto
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get("https://api.openalex.org/works", params=params)
            response.raise_for_status()
        output = []
        for item in response.json().get("results", []):
            abstract_index = item.get("abstract_inverted_index") or {}
            abstract = " ".join(word for word, positions in sorted(abstract_index.items(), key=lambda pair: min(pair[1]) if pair[1] else 0))
            output.append(ScholarlyRecord(
                title=_text(item.get("display_name")),
                authors=[_text(a.get("author", {}).get("display_name")) for a in item.get("authorships", [])],
                year=item.get("publication_year"),
                venue=_text((item.get("primary_location") or {}).get("source", {}).get("display_name")),
                abstract=abstract,
                doi=_doi(item.get("doi")),
                url=_text((item.get("primary_location") or {}).get("landing_page_url") or item.get("id")),
                source="OpenAlex",
                source_id=_text(item.get("id")),
                work_type=_text(item.get("type")),
                language=_text(item.get("language")),
                cited_by_count=int(item.get("cited_by_count") or 0),
                is_open_access=(item.get("open_access") or {}).get("is_oa"),
                is_retracted=bool(item.get("is_retracted")),
                peer_reviewed=item.get("type") not in {"preprint", "posted-content"},
            ))
        return output

    async def _search_crossref(self, query: str, limit: int, year_from: int | None, year_to: int | None):
        filters = []
        if year_from:
            filters.append(f"from-pub-date:{year_from}-01-01")
        if year_to:
            filters.append(f"until-pub-date:{year_to}-12-31")
        params: Dict[str, Any] = {"query.bibliographic": query, "rows": min(limit, 100), "select": "DOI,title,author,published,container-title,abstract,URL,type,language,is-referenced-by-count"}
        if filters:
            params["filter"] = ",".join(filters)
        if self.mailto:
            params["mailto"] = self.mailto
        async with httpx.AsyncClient(timeout=self.timeout, headers={"User-Agent": f"LiteratureReviewAssistant/1.0 (mailto:{self.mailto})"}) as client:
            response = await client.get("https://api.crossref.org/works", params=params)
            response.raise_for_status()
        output = []
        for item in response.json().get("message", {}).get("items", []):
            parts = ((item.get("published") or {}).get("date-parts") or [[]])[0]
            authors = [" ".join(filter(None, [a.get("given"), a.get("family")])) for a in item.get("author", [])]
            abstract = re.sub(r"<[^>]+>", " ", _text(item.get("abstract")))
            output.append(ScholarlyRecord(
                title=_text(item.get("title")), authors=authors, year=parts[0] if parts else None,
                venue=_text(item.get("container-title")), abstract=abstract, doi=_doi(item.get("DOI")),
                url=_text(item.get("URL")), source="Crossref", source_id=_text(item.get("DOI")),
                work_type=_text(item.get("type")), language=_text(item.get("language")),
                cited_by_count=int(item.get("is-referenced-by-count") or 0), peer_reviewed=True,
            ))
        return output

    async def _search_arxiv(self, query: str, limit: int, year_from: int | None, year_to: int | None):
        params = {"search_query": f"all:{query}", "start": 0, "max_results": limit, "sortBy": "relevance"}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            response = await client.get("https://export.arxiv.org/api/query", params=params)
            response.raise_for_status()
        ns = {"a": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
        output = []
        for entry in ET.fromstring(response.text).findall("a:entry", ns):
            published = _text(entry.findtext("a:published", default="", namespaces=ns))
            year = int(published[:4]) if published[:4].isdigit() else None
            if year_from and year and year < year_from or year_to and year and year > year_to:
                continue
            source_id = _text(entry.findtext("a:id", default="", namespaces=ns)).rsplit("/", 1)[-1]
            output.append(ScholarlyRecord(
                title=" ".join(_text(entry.findtext("a:title", default="", namespaces=ns)).split()),
                authors=[_text(a.findtext("a:name", default="", namespaces=ns)) for a in entry.findall("a:author", ns)],
                year=year, venue="arXiv", abstract=" ".join(_text(entry.findtext("a:summary", default="", namespaces=ns)).split()),
                doi=_doi(entry.findtext("arxiv:doi", default="", namespaces=ns)),
                url=_text(entry.findtext("a:id", default="", namespaces=ns)), source="arXiv", source_id=source_id,
                work_type="preprint", peer_reviewed=False, is_open_access=True,
            ))
        return output

    async def _search_pubmed(self, query: str, limit: int, year_from: int | None, year_to: int | None):
        term = query
        if year_from or year_to:
            term += f" AND ({year_from or 1800}:{year_to or 3000}[pdat])"
        common = {"db": "pubmed", "retmode": "json", "api_key": self.ncbi_key or None, "tool": "literature_review_assistant", "email": self.mailto or None}
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            search = await client.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi", params={**common, "term": term, "retmax": limit})
            search.raise_for_status()
            ids = search.json().get("esearchresult", {}).get("idlist", [])
            if not ids:
                return []
            summary = await client.get("https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi", params={**common, "id": ",".join(ids)})
            summary.raise_for_status()
        data = summary.json().get("result", {})
        output = []
        for pmid in ids:
            item = data.get(pmid, {})
            pubdate = _text(item.get("pubdate"))
            year_match = re.search(r"\d{4}", pubdate)
            article_ids = {x.get("idtype"): x.get("value") for x in item.get("articleids", [])}
            output.append(ScholarlyRecord(
                title=_text(item.get("title")), authors=[_text(a.get("name")) for a in item.get("authors", [])],
                year=int(year_match.group()) if year_match else None, venue=_text(item.get("fulljournalname")),
                doi=_doi(article_ids.get("doi")), url=f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
                source="PubMed", source_id=pmid, work_type=_text(item.get("pubtype")) or "journal-article",
                peer_reviewed=True, metadata={"pmid": pmid},
            ))
        return output

    @staticmethod
    def deduplicate(records: Iterable[ScholarlyRecord]) -> List[ScholarlyRecord]:
        merged: Dict[str, ScholarlyRecord] = {}
        for record in records:
            if not record.title:
                continue
            key = record.canonical_key
            current = merged.get(key)
            if not current:
                merged[key] = record
                continue
            if len(record.abstract) > len(current.abstract):
                current.abstract = record.abstract
            current.cited_by_count = max(current.cited_by_count, record.cited_by_count)
            current.is_retracted = current.is_retracted or record.is_retracted
            if record.source not in current.source:
                current.source = f"{current.source}, {record.source}"
        return list(merged.values())

