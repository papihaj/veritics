from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any


def normalize_text(text: str) -> str:
    """Normalize text for fuzzy containment checks."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text.lower()).strip()


def build_chunk_lookup(chunks: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Build a lookup of chunk_id -> {content, source}."""
    lookup: dict[str, dict[str, Any]] = {}
    for chunk in chunks:
        chunk_id = chunk.get("id")
        if not chunk_id:
            continue
        metadata = chunk.get("metadata") or {}
        lookup[chunk_id] = {
            "content": chunk.get("content", ""),
            "source": (metadata.get("source") or ""),
        }
    return lookup


def evidence_quotes_supported(
    evidence_quotes: Iterable[str], chunk_contents: Iterable[str]
) -> bool:
    """Return True if all evidence quotes appear in the provided chunk contents."""
    quotes = [q for q in (evidence_quotes or []) if q and q.strip()]
    if not quotes:
        return False

    normalized_contents = [normalize_text(c) for c in chunk_contents if c]
    if not normalized_contents:
        return False

    for quote in quotes:
        normalized_quote = normalize_text(quote)
        if not normalized_quote:
            return False
        if not any(normalized_quote in content for content in normalized_contents):
            return False

    return True


def sources_are_credible(
    chunk_ids: Iterable[str],
    chunk_lookup: dict[str, dict[str, Any]],
    credible_sources: Iterable[str],
    allow_unverified: bool = False,
) -> bool:
    """Return True if all chunk sources match a credible source allowlist."""
    if allow_unverified:
        return True

    ids = [cid for cid in (chunk_ids or []) if cid]
    if not ids:
        return False

    allowlist = [s.lower().strip() for s in (credible_sources or []) if s and s.strip()]
    if not allowlist:
        return False

    for chunk_id in ids:
        source = (chunk_lookup.get(chunk_id, {}) or {}).get("source", "")
        if not source:
            return False
        source_lower = source.lower()
        if not any(token in source_lower for token in allowlist):
            return False

    return True


def filter_grounded_items(
    items: list[dict[str, Any]],
    chunks: list[dict[str, Any]],
    require_credible_sources: bool = False,
    credible_sources: Iterable[str] = None,
    allow_unverified_sources: bool = False,
) -> list[dict[str, Any]]:
    """
    Filter extracted items to those grounded in retrieved chunks.

    Each item is expected to include:
    - source_chunk_ids: list of chunk ids used
    - evidence_quotes: list of verbatim quotes from the document excerpts
    """
    if not items:
        return []

    chunk_lookup = build_chunk_lookup(chunks)
    chunk_ids_set = set(chunk_lookup.keys())

    grounded_items: list[dict[str, Any]] = []
    for item in items:
        source_chunk_ids = item.get("source_chunk_ids") or []
        if isinstance(source_chunk_ids, str):
            source_chunk_ids = [source_chunk_ids]
        evidence_quotes = item.get("evidence_quotes") or []
        if isinstance(evidence_quotes, str):
            evidence_quotes = [evidence_quotes]

        if not source_chunk_ids or any(cid not in chunk_ids_set for cid in source_chunk_ids):
            continue

        chunk_contents = [
            chunk_lookup[cid]["content"] for cid in source_chunk_ids if cid in chunk_lookup
        ]
        if not evidence_quotes_supported(evidence_quotes, chunk_contents):
            continue

        if require_credible_sources and not sources_are_credible(
            source_chunk_ids,
            chunk_lookup,
            credible_sources,
            allow_unverified=allow_unverified_sources,
        ):
            continue

        grounded_items.append(item)

    return grounded_items
