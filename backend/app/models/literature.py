"""Persistence models for literature-review projects and evidence screening."""

import uuid
from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import relationship

from core.database import Base


class ReviewProject(Base):
    __tablename__ = "review_projects"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    research_question = Column(Text, nullable=False)
    review_type = Column(String(32), default="narrative", nullable=False)
    status = Column(String(32), default="draft", nullable=False)
    config = Column(JSONB, default=dict, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    candidates = relationship("ReviewCandidate", back_populates="project", cascade="all, delete-orphan")


class ScholarlyWork(Base):
    __tablename__ = "scholarly_works"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    canonical_key = Column(String(1000), unique=True, nullable=False, index=True)
    doi = Column(String(255), index=True)
    title = Column(Text, nullable=False)
    authors = Column(JSONB, default=list, nullable=False)
    year = Column(Integer)
    venue = Column(Text)
    abstract = Column(Text)
    work_type = Column(String(100))
    language = Column(String(32))
    source_records = Column(JSONB, default=dict, nullable=False)
    cited_by_count = Column(Integer, default=0)
    is_open_access = Column(Boolean)
    is_retracted = Column(Boolean, default=False, nullable=False)
    peer_reviewed = Column(Boolean)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class ReviewCandidate(Base):
    __tablename__ = "review_candidates"
    __table_args__ = (UniqueConstraint("project_id", "work_id", name="uq_review_candidate_work"),)
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id = Column(UUID(as_uuid=True), ForeignKey("review_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    work_id = Column(UUID(as_uuid=True), ForeignKey("scholarly_works.id", ondelete="CASCADE"), nullable=False, index=True)
    stage = Column(String(32), default="title_abstract")
    decision = Column(String(32), default="pending")
    exclusion_reason = Column(Text)
    relevance_score = Column(Integer)
    decided_by = Column(String(32), default="user")
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    project = relationship("ReviewProject", back_populates="candidates")
    work = relationship("ScholarlyWork")
    evidence = relationship("EvidenceItem", back_populates="candidate", cascade="all, delete-orphan")


class EvidenceItem(Base):
    __tablename__ = "evidence_items"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    candidate_id = Column(UUID(as_uuid=True), ForeignKey("review_candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    theme = Column(String(500), nullable=False)
    evidence_type = Column(String(64), default="finding")
    content = Column(Text, nullable=False)
    quote = Column(Text)
    page = Column(String(64))
    section = Column(String(255))
    confidence = Column(Integer, default=70)
    metadata_json = Column(JSONB, default=dict, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    candidate = relationship("ReviewCandidate", back_populates="evidence")

