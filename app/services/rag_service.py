import re
from typing import Any

from sqlalchemy.orm import Session

from app.db.schema import Chunk, ProjectFile, ProjectInsight
from app.intelligence.llm_client import build_context_from_chunks, get_llm_client


def _get_vectorizer():
    from app.extraction.vectorizer import get_vectorizer

    return get_vectorizer()


def _get_reranker():
    from app.intelligence.reranker import get_reranker

    return get_reranker()


def _get_pinecone_client():
    from app.models.pinecone_client import get_pinecone_client

    return get_pinecone_client()

# ---------------------------------------------------------------------------
# Static metadata used by get_asset_sections
# ---------------------------------------------------------------------------
ASSET_CATEGORY_INFO = {
    "manufacturing": {
        "name": "Manufacturing & CMC",
        "description": "Chemistry, manufacturing, controls, formulation, and production details",
    },
    "regulatory": {
        "name": "Regulatory",
        "description": "FDA/EMA submissions, approval status, regulatory pathways, and designations",
    },
    "clinical": {
        "name": "Clinical",
        "description": "Clinical trial data, efficacy results, safety profiles, and patient outcomes",
    },
    "commercial": {
        "name": "Commercial",
        "description": "Market analysis, competitive landscape, pricing, and commercialization",
    },
    "ip": {
        "name": "Intellectual Property",
        "description": "Patent landscape, exclusivity periods, and IP strategy",
    },
    "competitive": {
        "name": "Competitive Analysis",
        "description": "Competitive landscape from NCBI PubMed and ClinicalTrials.gov benchmarks",
    },
    "strategic": {
        "name": "Strategic",
        "description": "Strategic insights, partnership opportunities, and market positioning",
    },
    "risk": {
        "name": "Risk Analysis",
        "description": "Identified risks, concerns, and mitigation strategies",
    },
}


def _normalize_page(value: Any) -> int | None:
    if value is None:
        return None
    try:
        page = int(value)
    except (TypeError, ValueError):
        return None
    return page if page > 0 else None


def _resolve_page_from_chunks(db: Session, chunk_ids: list[str]) -> int | None:
    if not chunk_ids:
        return None
    numeric_ids: list[int] = []
    string_ids: list[str] = []
    for cid in chunk_ids:
        if cid is None:
            continue
        if isinstance(cid, int):
            numeric_ids.append(cid)
            continue
        cid_str = str(cid)
        if cid_str.isdigit():
            numeric_ids.append(int(cid_str))
        else:
            string_ids.append(cid_str)

    query = db.query(Chunk)
    if numeric_ids:
        query = query.filter(Chunk.id.in_(numeric_ids))
    elif string_ids:
        query = query.filter(Chunk.chroma_id.in_(string_ids))
    else:
        return None

    chunk = query.order_by(Chunk.chunk_index.asc()).first()
    if not chunk or not chunk.chunk_metadata:
        return None
    return _normalize_page(chunk.chunk_metadata.get("start_page") or chunk.chunk_metadata.get("page"))


def _resolve_page_by_content(
    db: Session, project_id: int, source: str | None, content: str | None
) -> int | None:
    if not source or not content:
        return None

    normalized_content = re.sub(r"\s+", " ", content.lower()).strip()
    if not normalized_content:
        return None

    # Pull candidate chunks for this source (limit for safety)
    candidates = (
        db.query(Chunk)
        .filter(
            Chunk.project_id == project_id,
            Chunk.chunk_metadata.isnot(None),
        )
        .limit(500)
        .all()
    )

    best_score = 0
    best_page = None

    # Precompute key tokens from insight content
    tokens = [t for t in re.findall(r"[a-z0-9]{5,}", normalized_content) if t]
    token_set = list(dict.fromkeys(tokens))[:20]

    for chunk in candidates:
        meta = chunk.chunk_metadata or {}
        if (meta.get("source") or "") != source:
            continue

        chunk_text = re.sub(r"\s+", " ", (chunk.content or "").lower()).strip()
        if not chunk_text:
            continue

        # Direct substring match is strongest
        if normalized_content[:120] and normalized_content[:120] in chunk_text:
            page = _normalize_page(meta.get("start_page") or meta.get("page"))
            if page:
                return page

        # Otherwise, score by token overlap
        score = sum(1 for t in token_set if t in chunk_text)
        if score > best_score:
            best_score = score
            best_page = _normalize_page(meta.get("start_page") or meta.get("page"))

    return best_page


def _resolve_insight_page(db: Session, insight: ProjectInsight) -> int | None:
    extra = insight.extra_data or {}
    page = _normalize_page(extra.get("start_page")) or _normalize_page(extra.get("page"))
    if page:
        return page
    chunk_ids = extra.get("source_chunk_ids") or []
    if isinstance(chunk_ids, str):
        chunk_ids = [chunk_ids]
    if chunk_ids:
        return _resolve_page_from_chunks(db, [cid for cid in chunk_ids if cid])
    single_chunk_id = extra.get("chunk_id")
    if single_chunk_id:
        return _resolve_page_from_chunks(db, [single_chunk_id])
    return _resolve_page_by_content(
        db,
        insight.project_id,
        extra.get("source"),
        insight.content,
    )

_BOILERPLATE_PATTERNS = re.compile(
    r"^(center for drug evaluation and research|"
    r"department of health and human services|"
    r"food and drug administration|"
    r"application number|"
    r"approval\s*(granted|letter)|"
    r"nda\s*\d|"
    r"bla\s*\d|"
    r"this is to certify|"
    r"reference id|"
    r"u\.?s\.?\s*department)",
    re.IGNORECASE,
)


def _is_boilerplate(text: str) -> bool:
    """Return True if text looks like a document cover-page header or stamp."""
    cleaned = text.strip().lower()
    # Very short all-caps style headers
    if len(cleaned) < 80 and cleaned.upper() == cleaned.rstrip(".").upper():
        if _BOILERPLATE_PATTERNS.search(cleaned):
            return True
    return bool(_BOILERPLATE_PATTERNS.match(cleaned))


CHATBOT_SECTION_KEYWORDS = {
    "Program Overview & Corporate": ["program overview", "corporate", "company overview"],
    "Preclinical/Biology": ["preclinical", "biology", "in vitro", "in vivo"],
    "Nonclinical/Toxicology": ["nonclinical", "toxicology", "tox", "safety pharmacology"],
    "CMC": ["cmc", "chemistry", "manufacturing", "controls", "formulation"],
    "Clinical": ["clinical", "trial", "phase"],
    "Regulatory": ["regulatory", "fda", "ema", "submission", "nda", "bla"],
    "Intellectual Property": ["intellectual property", "ip", "patent", "exclusivity"],
    "Legal / Corporate": ["legal", "corporate", "agreement", "contract"],
    "Manufacturing/CMO/Supply Chain": ["manufacturing", "cmo", "supply chain", "vendor"],
    "Commercial/Market": ["commercial", "market", "pricing", "reimbursement"],
}

CHATBOT_SECTION_CATEGORIES = {
    "Program Overview & Corporate": ["strategic", "molecule"],
    "Preclinical/Biology": ["molecule", "risk"],
    "Nonclinical/Toxicology": ["risk"],
    "CMC": ["manufacturing"],
    "Clinical": ["clinical"],
    "Regulatory": ["regulatory"],
    "Intellectual Property": ["ip"],
    "Legal / Corporate": ["strategic"],
    "Manufacturing/CMO/Supply Chain": ["manufacturing"],
    "Commercial/Market": ["commercial", "strategic", "benchmark"],
}

CHATBOT_ALL_CATEGORIES = [
    "clinical",
    "regulatory",
    "manufacturing",
    "ip",
    "commercial",
    "strategic",
    "risk",
    "molecule",
    "benchmark",
]


# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------
def _search_chunks(
    project_id: int,
    queries: list[str],
    chroma_client,
    vectorizer,
    n_results: int = 20,
    rerank_query: str | None = None,
    rerank_top_k: int = 15,
) -> list[dict[str, Any]]:
    """Run semantic search for the project and return deduplicated, reranked chunks.

    Args:
        rerank_query: If provided, rerank results using the cross-encoder.
                      Typically the primary question or extraction task.
        rerank_top_k: Number of chunks to keep after reranking.
    """
    seen_ids: set[str] = set()
    all_chunks: list[dict[str, Any]] = []

    # Batch-embed all queries at once instead of one-by-one
    try:
        query_embeddings = vectorizer.embed_batch(
            queries, batch_size=len(queries), show_progress=False
        )
    except Exception:
        return []

    for query_embedding in query_embeddings:
        try:
            results = chroma_client.search(
                query_embedding=query_embedding,
                n_results=n_results,
                where={"project_id": str(project_id)},
                namespace=f"project_{project_id}",
            )
            if not results.get("ids") or not results["ids"][0]:
                continue
            for i in range(len(results["ids"][0])):
                chunk_id = results["ids"][0][i]
                if chunk_id not in seen_ids:
                    seen_ids.add(chunk_id)
                    all_chunks.append({
                        "id": chunk_id,
                        "content": results["documents"][0][i],
                        "metadata": results["metadatas"][0][i] or {},
                        "distance": results["distances"][0][i],
                    })
        except Exception:
            continue

    all_chunks.sort(key=lambda x: x["distance"])

    # Apply cross-encoder reranking if a rerank query is provided
    if rerank_query and len(all_chunks) > 1:
        try:
            reranker = _get_reranker()
            all_chunks = reranker.rerank(rerank_query, all_chunks, top_k=rerank_top_k)
        except Exception:
            # Fall back to embedding-distance ordering
            pass

    return all_chunks


_COMPETITIVE_KEYWORDS = re.compile(
    r"\b(competitor|competitive landscape|market share|competing|rival|"
    r"differentiation|market positioning|vs\b|versus|compared to other|"
    r"other (?:drugs|therapies|treatments|companies)|landscape analysis)\b",
    re.IGNORECASE,
)


def _is_competitive_content(title: str | None, content: str | None) -> bool:
    """Return True if the insight text is primarily about competitive analysis."""
    text = f"{title or ''} {content or ''}"
    return bool(_COMPETITIVE_KEYWORDS.search(text))


def _filter_stored_insights(insights: list[ProjectInsight]) -> list[ProjectInsight]:
    """
    Filter stored insights. Since insights are already grounded during extraction
    in pipeline.py (via filter_grounded_items), we skip expensive re-validation.
    Just return all insights that have content.
    """
    if not insights:
        return []

    # Insights are already validated during extraction in pipeline.py
    # Just return insights that have content (basic sanity check)
    return [ins for ins in insights if ins.content]


def _project_has_inflight_files(db: Session, project_id: int) -> bool:
    """Return True if any files are pending or processing."""
    return (
        db.query(ProjectFile)
        .filter(
            ProjectFile.project_id == project_id,
            ProjectFile.status.in_(["pending", "processing"]),
        )
        .first()
        is not None
    )


def _project_has_any_tags(db: Session, project_id: int) -> bool:
    """Return True if any file has non-empty category tags."""
    files = db.query(ProjectFile.categories).filter(ProjectFile.project_id == project_id).all()
    for (categories,) in files:
        if categories:
            return True
    return False


def _get_project_tagged_categories(db: Session, project_id: int) -> set[str]:
    """
    Return the set of all categories tagged on files in this project.
    Maps user-facing tags (e.g., "Clinical") to internal category keys (e.g., "clinical").
    """
    tag_to_category = {
        "Clinical": "clinical",
        "Regulatory": "regulatory",
        "Manufacturing": "manufacturing",
        "IP": "ip",
        "Commercial": "commercial",
        "Other": "other",
    }

    files = db.query(ProjectFile.categories).filter(ProjectFile.project_id == project_id).all()
    tagged_categories = set()

    for (categories,) in files:
        if categories:
            for tag in categories:
                mapped = tag_to_category.get(tag)
                if mapped:
                    tagged_categories.add(mapped)

    return tagged_categories


def _get_tagged_filenames(db: Session, project_id: int) -> set[str]:
    """Return filenames of files that have at least one category tag."""
    files = (
        db.query(ProjectFile.filename, ProjectFile.categories)
        .filter(ProjectFile.project_id == project_id)
        .all()
    )
    return {filename for filename, categories in files if categories}


def _get_project_insight_status(db: Session, project_id: int) -> str:
    """
    Insight readiness status for UI:
    - processing: files still ingesting
    - awaiting_tags: no tags set yet
    - ready: safe to show stored insights
    """
    if _project_has_inflight_files(db, project_id):
        return "processing"
    if not _project_has_any_tags(db, project_id):
        return "awaiting_tags"
    return "ready"


def _matches_section(section: str, section_heading: str | None) -> bool:
    if not section:
        return True
    if not section_heading:
        return False

    normalized_heading = section_heading.lower()
    normalized_section = section.lower()
    if normalized_section in normalized_heading:
        return True

    keywords = CHATBOT_SECTION_KEYWORDS.get(section, [])
    return any(keyword in normalized_heading for keyword in keywords)


def _filter_chunks_by_section(chunks: list[dict[str, Any]], section: str) -> list[dict[str, Any]]:
    if not section or section.lower() == "all sections":
        return chunks

    filtered = []
    for chunk in chunks:
        metadata = chunk.get("metadata") or {}
        if _matches_section(section, metadata.get("section_heading")):
            filtered.append(chunk)
    return filtered


def _build_chat_queries(question: str, section: str) -> list[str]:
    queries = []
    normalized_question = question.strip()
    normalized_section = section.strip()
    if normalized_question:
        queries.append(normalized_question)
    if normalized_question and normalized_section:
        queries.append(f"{normalized_section} {normalized_question}")

    for keyword in CHATBOT_SECTION_KEYWORDS.get(section, []):
        if normalized_question:
            queries.append(f"{keyword} {normalized_question}")
        else:
            queries.append(keyword)

    if "risk" in normalized_question.lower():
        queries.append(f"{normalized_question} risk")
        if normalized_section:
            queries.append(f"{normalized_section} risk")

    # Deduplicate while preserving order
    seen = set()
    deduped = []
    for q in queries:
        if q and q not in seen:
            seen.add(q)
            deduped.append(q)
    return deduped


def _get_chatbot_categories(section: str, question: str) -> list[str]:
    if not section or section.lower() == "all sections":
        categories = list(CHATBOT_ALL_CATEGORIES)
    else:
        categories = list(CHATBOT_SECTION_CATEGORIES.get(section, []))

    lowered = question.lower()
    if "risk" in lowered and "risk" not in categories:
        categories.append("risk")
    if ("manufactur" in lowered or "cmc" in lowered) and "manufacturing" not in categories:
        categories.append("manufacturing")
    if any(term in lowered for term in ["competitive", "competitor", "landscape"]):
        if "benchmark" not in categories:
            categories.append("benchmark")
        if "commercial" not in categories:
            categories.append("commercial")

    return categories


def _build_citations_from_insights(
    db: Session, insights: list[ProjectInsight], limit: int = 5
) -> list[dict[str, Any]]:
    citations = []
    seen: set[tuple[str | None, int | None]] = set()

    for ins in insights:
        metadata = ins.extra_data or {}
        source = metadata.get("source")
        page = _resolve_insight_page(db, ins)

        if source is None and page is None:
            continue
        key = (source, page)
        if key in seen:
            continue
        seen.add(key)
        citations.append({"source": source, "page": page})
        if len(citations) >= limit:
            break

    return citations


def _merge_citations(
    primary: list[dict[str, Any]],
    secondary: list[dict[str, Any]],
    limit: int = 5,
) -> list[dict[str, Any]]:
    merged = []
    seen: set[tuple[str | None, int | None]] = set()

    for group in (primary, secondary):
        for item in group:
            key = (item.get("source"), item.get("page"))
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
            if len(merged) >= limit:
                return merged

    return merged


def _build_citations(chunks: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    citations = []
    seen: set[tuple[str | None, int | None]] = set()

    for chunk in chunks:
        metadata = chunk.get("metadata") or {}
        source = metadata.get("source")
        page_value = (
            metadata.get("start_page")
            if metadata.get("start_page") is not None
            else metadata.get("page")
        )
        page = None
        if page_value is not None:
            try:
                page = int(page_value)
            except (TypeError, ValueError):
                page = None

        key = (source, page)
        if key in seen:
            continue
        seen.add(key)
        citations.append({"source": source, "page": page})
        if len(citations) >= limit:
            break

    return citations


# ---------------------------------------------------------------------------
# Public API – one function per analysis endpoint
# ---------------------------------------------------------------------------
def get_key_findings(db: Session, project_id: int) -> tuple[list[dict[str, Any]], str]:
    """Return one major finding per section for a project.

    Pulls the top finding from each insight category that matches the file tags
    (e.g. Clinical tag → clinical insights), plus competitive analysis from
    benchmark data.  Falls back to key_finding insights for categories that
    have tagged files but no category-specific insights.
    """
    status = _get_project_insight_status(db, project_id)
    if status != "ready":
        return [], status

    tagged_filenames = _get_tagged_filenames(db, project_id)
    if not tagged_filenames:
        return [], "ready"

    # Only show sections that correspond to actual file tags
    tagged_categories = _get_project_tagged_categories(db, project_id)

    # Map internal category keys to display labels
    section_categories = [
        ("clinical", "Clinical"),
        ("regulatory", "Regulatory"),
        ("manufacturing", "Manufacturing / CMC"),
        ("ip", "Intellectual Property"),
        ("commercial", "Commercial"),
        ("strategic", "Strategic"),
        ("risk", "Risk / Toxicology"),
    ]

    results: list[dict[str, Any]] = []
    covered_sections: set[str] = set()

    for cat_key, cat_label in section_categories:
        # Only include categories that have at least one tagged file
        if cat_key not in tagged_categories:
            continue

        insights = (
            db.query(ProjectInsight)
            .filter(
                ProjectInsight.project_id == project_id,
                ProjectInsight.category == cat_key,
            )
            .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
            .limit(5)
            .all()
        )
        # Pick the first insight whose content is substantive (not just a heading)
        chosen = None
        for ins in insights:
            if not ins.content:
                continue
            source = (ins.extra_data or {}).get("source")
            if source and source not in tagged_filenames:
                continue
            # Skip if content is basically just the title/heading
            content_clean = ins.content.strip().rstrip(".").lower()
            title_clean = (ins.title or "").strip().rstrip(".").lower()
            if title_clean and content_clean == title_clean:
                continue
            if len(content_clean) < 30:
                continue
            if _is_boilerplate(content_clean):
                continue
            chosen = ins
            break
        if not chosen:
            continue
        source = (chosen.extra_data or {}).get("source")
        covered_sections.add(cat_key)
        results.append({
            "id": chosen.id,
            "content": chosen.content,
            "section_heading": cat_label,
            "chunk_type": "text",
            "page": _resolve_insight_page(db, chosen),
            "source": source,
            "source_excerpt": "",
            "category": cat_key,
        })

    # Fall back to key_finding insights for tagged categories with no
    # category-specific insights (e.g. extraction returned nothing)
    missing_categories = tagged_categories - covered_sections
    if missing_categories:
        kf_insights = (
            db.query(ProjectInsight)
            .filter(
                ProjectInsight.project_id == project_id,
                ProjectInsight.category == "key_finding",
            )
            .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
            .all()
        )
        # Try to match key_finding insights to missing categories by section heading
        cat_label_map = dict(section_categories)
        used_kf_ids: set[int] = set()
        for cat_key in missing_categories:
            cat_label = cat_label_map.get(cat_key)
            if not cat_label:
                continue
            for kf in kf_insights:
                if kf.id in used_kf_ids:
                    continue
                if not kf.content:
                    continue
                source = (kf.extra_data or {}).get("source")
                if source and source not in tagged_filenames:
                    continue
                # Skip if content is basically just the title/heading
                content_clean = kf.content.strip().rstrip(".").lower()
                title_clean = (kf.title or "").strip().rstrip(".").lower()
                if title_clean and content_clean == title_clean:
                    continue
                if len(content_clean) < 30:
                    continue
                # Skip document cover-page boilerplate
                if _is_boilerplate(content_clean):
                    continue
                used_kf_ids.add(kf.id)
                results.append({
                    "id": kf.id,
                    "content": kf.content,
                    "section_heading": cat_label,
                    "chunk_type": "text",
                    "page": _resolve_insight_page(db, kf),
                    "source": source,
                    "source_excerpt": "",
                    "category": cat_key,
                })
                break  # One finding per section

    # Add competitive analysis finding from benchmark insights
    benchmark_insight = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "benchmark",
        )
        .first()
    )
    if benchmark_insight and benchmark_insight.extra_data:
        extra = benchmark_insight.extra_data
        # Build a summary from benchmark data
        n_articles = len(extra.get("pubmed_articles", []))
        n_trials = len(extra.get("clinical_trials", []))
        mol_ctx = extra.get("molecule_context") or {}
        indication = mol_ctx.get("indication", "the target indication")
        summary_parts = []
        if n_articles:
            summary_parts.append(f"{n_articles} related PubMed publications found")
        if n_trials:
            summary_parts.append(f"{n_trials} active/completed clinical trials identified")
        if summary_parts:
            content = f"Competitive landscape for {indication}: " + "; ".join(summary_parts) + "."
            results.append({
                "id": benchmark_insight.id,
                "content": content,
                "section_heading": "Competitive Analysis",
                "chunk_type": "text",
                "page": None,
                "source": None,
                "source_excerpt": "",
                "category": "benchmark",
            })

    return results, "ready"


def get_risks(db: Session, project_id: int) -> tuple[list[dict[str, Any]], str]:
    """Return risks from stored insights.

    Only returns data if at least one file has been tagged.
    """
    status = _get_project_insight_status(db, project_id)
    if status != "ready":
        return [], status

    # Only return risks if at least one file is tagged
    tagged_filenames = _get_tagged_filenames(db, project_id)
    if not tagged_filenames:
        return [], "ready"

    insights = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "risk",
        )
        .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
        .all()
    )

    insights = _filter_stored_insights(insights)
    if insights:
        # Filter to only include risks from tagged files
        filtered_results = []
        for ins in insights:
            source = (ins.extra_data or {}).get("source")
            if source and source in tagged_filenames:
                filtered_results.append({
                    "id": ins.id,
                    "content": ins.content,
                    "category": ins.title or "General",
                    "severity": (ins.importance or "medium").title(),
                    "evidence": (ins.extra_data or {}).get("evidence"),
                    "mitigation": (ins.extra_data or {}).get("mitigation"),
                    "regulatory_implication": (ins.extra_data or {}).get("regulatory_implication"),
                    "source": source,
                    "evidence_quotes": (ins.extra_data or {}).get("evidence_quotes", []),
                    "source_chunk_ids": (ins.extra_data or {}).get("source_chunk_ids", []),
                })
        return filtered_results, "ready"

    return [], "ready"


def get_molecule_data(db: Session, project_id: int) -> tuple[dict[str, Any] | None, str]:
    """Return molecule/drug data from stored insights.

    Only returns data if at least one file has been tagged.
    """
    status = _get_project_insight_status(db, project_id)
    if status != "ready":
        return None, status

    # Only return molecule data if at least one file is tagged
    tagged_filenames = _get_tagged_filenames(db, project_id)
    if not tagged_filenames:
        return None, "ready"

    # Check for stored molecule insights
    insight = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "molecule",
        )
        .first()
    )

    if insight and insight.extra_data:
        # Only return if the source file is tagged
        source = insight.extra_data.get("source")
        if source and source not in tagged_filenames:
            return None, "ready"

        extra = insight.extra_data
        return (
            {
                "name": extra.get("name"),
                "mechanism": extra.get("mechanism"),
                "target": extra.get("target"),
                "indication": extra.get("indication"),
                "phase": extra.get("phase"),
                "chemical_class": extra.get("chemical_class"),
                "route_of_administration": extra.get("route_of_administration"),
                "key_findings": extra.get("key_findings", []),
                "evidence_quotes": extra.get("evidence_quotes", []),
                "source_chunk_ids": extra.get("source_chunk_ids", []),
                "chunks": [],  # Chunks not stored, but not needed for display
            },
            "ready",
        )

    return None, "ready"


def get_clinical_highlights(
    db: Session, project_id: int
) -> tuple[list[dict[str, Any]], str]:
    """Return clinical highlights from stored insights.

    Only returns data if at least one file is tagged with 'Clinical'.
    """
    status = _get_project_insight_status(db, project_id)
    if status != "ready":
        return [], status

    # Only return clinical data if a file is tagged "Clinical"
    tagged_categories = _get_project_tagged_categories(db, project_id)
    if "clinical" not in tagged_categories:
        return [], "ready"

    insights = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "clinical",
        )
        .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
        .all()
    )

    insights = _filter_stored_insights(insights)
    # Exclude competitive-themed insights that were mis-categorised as clinical
    insights = [ins for ins in insights if not _is_competitive_content(ins.title, ins.content)]
    if insights:
        return (
            [
                {
                    "id": ins.id,
                    "content": ins.content,
                    "title": ins.title,
                    "trial_phase": (ins.extra_data or {}).get("trial_phase"),
                    "endpoint": (ins.extra_data or {}).get("endpoint"),
                    "result": (ins.extra_data or {}).get("result"),
                    "statistical_significance": (ins.extra_data or {}).get(
                        "statistical_significance"
                    ),
                    "patient_population": (ins.extra_data or {}).get("patient_population"),
                    "regulatory_implication": (ins.extra_data or {}).get("regulatory_implication"),
                    "source": (ins.extra_data or {}).get("source"),
                    "page": _resolve_insight_page(db, ins),
                    "evidence_quotes": (ins.extra_data or {}).get("evidence_quotes", []),
                    "source_chunk_ids": (ins.extra_data or {}).get("source_chunk_ids", []),
                }
                for ins in insights
            ],
            "ready",
        )

    return [], "ready"


def get_strategic_highlights(
    db: Session, project_id: int
) -> tuple[list[dict[str, Any]], str]:
    """Return strategic highlights from stored insights.

    Only returns data if at least one file has been tagged.
    """
    status = _get_project_insight_status(db, project_id)
    if status != "ready":
        return [], status

    # Only return strategic data if at least one file is tagged
    tagged_filenames = _get_tagged_filenames(db, project_id)
    if not tagged_filenames:
        return [], "ready"

    insights = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "strategic",
        )
        .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
        .all()
    )

    # Insights are already grounded during extraction in pipeline.py
    insights = _filter_stored_insights(insights)
    if insights:
        # Filter to only include insights from tagged files
        filtered_results = []
        for ins in insights:
            source = (ins.extra_data or {}).get("source")
            if source and source in tagged_filenames:
                filtered_results.append({
                    "id": ins.id,
                    "content": ins.content,
                    "category": ins.title or "General",
                    "importance": (ins.importance or "medium").title(),
                    "actionable_insight": (ins.extra_data or {}).get("actionable_insight"),
                    "regulatory_implication": (ins.extra_data or {}).get("regulatory_implication"),
                    "source": source,
                    "page": _resolve_insight_page(db, ins),
                    "evidence_quotes": (ins.extra_data or {}).get("evidence_quotes", []),
                    "source_chunk_ids": (ins.extra_data or {}).get("source_chunk_ids", []),
                })
        return filtered_results, "ready"

    return [], "ready"


def get_asset_sections(
    db: Session, project_id: int
) -> tuple[list[dict[str, Any]], str]:
    """Return pre-extracted insights grouped by asset category.

    Only returns categories that have corresponding file tags.
    """
    status = _get_project_insight_status(db, project_id)
    if status != "ready":
        return [], status

    # Get categories that are actually tagged on files
    tagged_categories = _get_project_tagged_categories(db, project_id)
    if not tagged_categories:
        return [], "ready"

    # Only query for categories that are tagged
    categories_to_query = [
        cat for cat in ASSET_CATEGORY_INFO.keys() if cat in tagged_categories
    ]
    if not categories_to_query:
        return [], "ready"

    insights = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category.in_(categories_to_query),
        )
        .order_by(
            ProjectInsight.category,
            ProjectInsight.importance.desc(),
            ProjectInsight.created_at.desc(),
        )
        .all()
    )
    # Insights are already grounded during extraction in pipeline.py
    insights = _filter_stored_insights(insights)

    # Group by category
    category_items: dict[str, list[dict[str, Any]]] = {}
    for ins in insights:
        cat = ins.category
        # Reclassify competitive-themed insights out of clinical
        if cat == "clinical" and _is_competitive_content(ins.title, ins.content):
            cat = "competitive"
        if cat not in category_items:
            category_items[cat] = []

        metadata = ins.extra_data or {}
        category_items[cat].append(
            {
                "id": ins.id,
                "title": ins.title or f"{cat.title()} Finding",
                "content": ins.content,
                "source": metadata.get("source"),
                "page": _resolve_insight_page(db, ins),
                "importance": ins.importance or "medium",
                "regulatory_implication": metadata.get("regulatory_implication"),
                "tags": metadata.get("tags", []),
            }
        )

    # Fall back to key_finding insights for tagged categories with no
    # category-specific insights
    missing = [c for c in categories_to_query if c not in category_items]
    if missing:
        kf_insights = (
            db.query(ProjectInsight)
            .filter(
                ProjectInsight.project_id == project_id,
                ProjectInsight.category == "key_finding",
            )
            .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
            .all()
        )
        kf_insights = _filter_stored_insights(kf_insights)
        tagged_filenames = _get_tagged_filenames(db, project_id)
        for cat_key in missing:
            items_for_cat = []
            for kf in kf_insights:
                source = (kf.extra_data or {}).get("source")
                if source and source not in tagged_filenames:
                    continue
                items_for_cat.append({
                    "id": kf.id,
                    "title": kf.title or "Key Finding",
                    "content": kf.content,
                    "source": source,
                    "page": (
                        (kf.extra_data or {}).get("start_page")
                        if (kf.extra_data or {}).get("start_page") is not None
                        else (kf.extra_data or {}).get("page")
                    ),
                    "importance": kf.importance or "medium",
                    "tags": [],
                })
            if items_for_cat:
                category_items[cat_key] = items_for_cat

    # Add competitive analysis from benchmark insights
    benchmark_insight = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "benchmark",
        )
        .first()
    )
    if benchmark_insight and benchmark_insight.extra_data:
        extra = benchmark_insight.extra_data
        competitive_items = []

        # Add PubMed articles as items
        for article in extra.get("pubmed_articles", [])[:10]:
            competitive_items.append({
                "id": f"pubmed-{article.get('pmid', '')}",
                "title": article.get("title", "PubMed Article"),
                "content": article.get("abstract", "No abstract available."),
                "source": article.get("journal", "PubMed"),
                "page": None,
                "importance": "medium",
                "tags": ["PubMed", str(article.get("year", ""))],
            })

        # Add clinical trials as items
        for trial in extra.get("clinical_trials", [])[:10]:
            status = (trial.get("status") or "").replace("_", " ").title()
            competitive_items.append({
                "id": f"trial-{trial.get('nct_id', '')}",
                "title": f"{trial.get('nct_id', '')} — {trial.get('title', 'Clinical Trial')}",
                "content": f"Phase: {trial.get('phase', 'N/A')}. Status: {status}. "
                           f"Sponsor: {trial.get('sponsor', 'N/A')}. "
                           f"Enrollment: {trial.get('enrollment', 'N/A')}.",
                "source": "ClinicalTrials.gov",
                "page": None,
                "importance": "medium",
                "tags": ["ClinicalTrials.gov", trial.get("phase", "")],
            })

        if competitive_items:
            category_items["competitive"] = competitive_items

    return (
        [
            {
                "category": info["name"],
                "description": info["description"],
                "items": category_items[cat_key][:20],
                "total_count": len(category_items[cat_key]),
            }
            for cat_key, info in ASSET_CATEGORY_INFO.items()
            if cat_key in category_items and category_items[cat_key]
        ],
        "ready",
    )


def answer_question(
    db: Session,
    project_id: int,
    question: str,
    section: str,
) -> tuple[str, list[dict[str, Any]]]:
    vectorizer = _get_vectorizer()
    chroma_client = _get_pinecone_client()

    # Prefer pre-extracted ProjectInsight data (same as Asset Hub) for relevance
    insight_context_lines: list[str] = []
    insight_citations: list[dict[str, Any]] = []
    if _get_project_insight_status(db, project_id) == "ready":
        categories = _get_chatbot_categories(section, question)
        if categories:
            insights = (
                db.query(ProjectInsight)
                .filter(
                    ProjectInsight.project_id == project_id,
                    ProjectInsight.category.in_(categories),
                )
                .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
                .all()
            )
            insights = _filter_stored_insights(insights)

            tagged_filenames = _get_tagged_filenames(db, project_id)
            if tagged_filenames:
                filtered = []
                for ins in insights:
                    source = (ins.extra_data or {}).get("source")
                    if source and source not in tagged_filenames:
                        continue
                    filtered.append(ins)
                insights = filtered

            for ins in insights[:20]:
                metadata = ins.extra_data or {}
                source = metadata.get("source")
                page = metadata.get("start_page") or metadata.get("page")
                source_bits = []
                if source:
                    source_bits.append(f"Source: {source}")
                if page is not None:
                    source_bits.append(f"Page: {page}")
                suffix = f" ({', '.join(source_bits)})" if source_bits else ""
                title = ins.title or f"{ins.category.title()} Insight"
                insight_context_lines.append(f"[{ins.category}] {title}: {ins.content}{suffix}")

            insight_citations = _build_citations_from_insights(db, insights)

    queries = _build_chat_queries(question, section)
    raw_chunks = _search_chunks(
        project_id,
        queries,
        chroma_client,
        vectorizer,
        n_results=20,
        rerank_query=question,
        rerank_top_k=15,
    )

    section_chunks = _filter_chunks_by_section(raw_chunks, section)
    top_chunks = section_chunks[:15]
    context = build_context_from_chunks(top_chunks)

    if not insight_context_lines and not context:
        return (
            "I could not find sources for that section yet. Try another section or upload more documents.",
            [],
        )

    llm = get_llm_client()
    insight_context = "\n".join(insight_context_lines) if insight_context_lines else "None available."
    excerpt_context = context if context else "None available."

    prompt = (
        "You are a pharma diligence analyst. Answer the user question using only the "
        "stored insights and document excerpts provided. If the answer is not present, say "
        "you could not find it in the current section sources. Keep the answer concise and factual.\n\n"
        f"QUESTION: {question}\n\n"
        f"STORED INSIGHTS:\n{insight_context}\n\n"
        f"DOCUMENT EXCERPTS:\n{excerpt_context}\n"
    )

    answer = (llm.generate(prompt) or "").strip()
    if not answer:
        answer = (
            "I could not find enough information in the selected section to answer that question."
        )

    chunk_citations = _build_citations(top_chunks)
    citations = _merge_citations(insight_citations, chunk_citations)
    return answer, citations
