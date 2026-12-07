"""Pydantic request and response schemas for BRIDGE API."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class NaturalLanguageRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)
    limit: int | None = Field(default=None, ge=1, le=1000)


class SQLRequest(BaseModel):
    sql: str = Field(..., min_length=1, max_length=10000)
    params: list[Any] = Field(default_factory=list)
    natural_language: str | None = None
    record_history: bool = True


class DatabaseConnectRequest(BaseModel):
    path: str = Field(..., min_length=1)


class VocabularyEntryCreate(BaseModel):
    term: str = Field(..., min_length=1, max_length=200)
    canonical_operation: str = Field(..., min_length=1, max_length=80)
    category: str = Field(..., min_length=1, max_length=80)
    synonyms: list[str] = Field(default_factory=list)
    phrase_patterns: list[str] = Field(default_factory=list)
    context_requirements: str = ""
    priority: int = Field(default=65, ge=1, le=100)
    supported_operations: list[str] = Field(default_factory=list)
    entity_categories: list[str] = Field(default_factory=list)
    target_mapping: str = ""


class VocabularyEntryUpdate(BaseModel):
    term: str | None = None
    canonical_operation: str | None = None
    category: str | None = None
    synonyms: list[str] | None = None
    phrase_patterns: list[str] | None = None
    context_requirements: str | None = None
    priority: int | None = Field(default=None, ge=1, le=100)
    supported_operations: list[str] | None = None
    entity_categories: list[str] | None = None
    target_mapping: str | None = None


class VocabularyTestRequest(BaseModel):
    sentence: str = Field(..., min_length=1, max_length=1000)


class VocabularyImportRequest(BaseModel):
    entries: list[dict[str, Any]]
    overwrite: bool = False


class SavedQueryCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    category: str = "General"
    natural_language: str = Field(..., min_length=1)
    sql_query: str = Field(..., min_length=1)


class SavedQueryUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    category: str | None = None
    natural_language: str | None = None
    sql_query: str | None = None


class SettingsUpdateRequest(BaseModel):
    default_limit: int | None = Field(default=None, ge=1, le=1000)
    confidence_threshold: float | None = Field(default=None, ge=0.1, le=0.95)
    fuzzy_threshold: float | None = Field(default=None, ge=50, le=100)
    query_timeout_ms: int | None = Field(default=None, ge=500, le=30000)
    auto_execute: bool | None = None


class EvaluationRunRequest(BaseModel):
    test_ids: list[str] | None = None
