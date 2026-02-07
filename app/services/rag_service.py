from typing import Any

from sqlalchemy.orm import Session

from app.db.schema import ProjectFile, ProjectInsight
from app.extraction.vectorizer import get_vectorizer
from app.intelligence.llm_client import build_context_from_chunks, get_llm_client
from app.models.chroma_client import get_chroma_client

# ---------------------------------------------------------------------------
# Static metadata used by get_asset_sections
# ---------------------------------------------------------------------------
ASSET_CATEGORY_INFO = {
    "clinical": {
        "name": "Clinical",
        "description": "Clinical trial data, efficacy results, safety profiles, and patient outcomes",
    },
    "regulatory": {
        "name": "Regulatory",
        "description": "FDA/EMA submissions, approval status, regulatory pathways, and designations",
    },
    "manufacturing": {
        "name": "Manufacturing & CMC",
        "description": "Chemistry, manufacturing, controls, formulation, and production details",
    },
    "ip": {
        "name": "Intellectual Property",
        "description": "Patent landscape, exclusivity periods, and IP strategy",
    },
    "commercial": {
        "name": "Commercial",
        "description": "Market analysis, competitive landscape, pricing, and commercialization",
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


<<<<<<< HEAD
# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------
def _search_chunks(
    project_id: int,
    queries: list[str],
    chroma_client,
    vectorizer,
    n_results: int = 12,
) -> list[dict[str, Any]]:
    """Run semantic search for the project and return deduplicated chunks."""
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
    return all_chunks


=======
>>>>>>> 0130f5c8fa67ae3474a135e28e2c3e7f61fd19d9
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


def _build_citations(chunks: list[dict[str, Any]], limit: int = 5) -> list[dict[str, Any]]:
    citations = []
    seen: set[tuple[str | None, int | None]] = set()

    for chunk in chunks:
        metadata = chunk.get("metadata") or {}
        source = metadata.get("source")
        page_value = metadata.get("start_page")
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


def _search_chunks(
    project_id: int,
    queries: list[str],
    chroma_client,
    vectorizer,
    n_results: int = 12,
) -> list[dict[str, Any]]:
    """Run semantic search for the project and return deduplicated chunks."""
    seen_ids: set[str] = set()
    all_chunks: list[dict[str, Any]] = []

    for query in queries:
        try:
            results = chroma_client.search_by_text(
                query_text=query,
                vectorizer=vectorizer,
                n_results=n_results,
                where={"project_id": str(project_id)},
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
    return all_chunks


# ---------------------------------------------------------------------------
# Public API – one function per analysis endpoint
# ---------------------------------------------------------------------------
def get_key_findings(db: Session, project_id: int) -> tuple[list[dict[str, Any]], str]:
    """Return key findings for a project.

    Only returns findings from files that have been tagged with at least one category.
    """
    status = _get_project_insight_status(db, project_id)
    if status != "ready":
        return [], status

    # Get filenames that have tags - only show findings from tagged files
    tagged_filenames = _get_tagged_filenames(db, project_id)
    if not tagged_filenames:
        return [], "ready"

    # Check for pre-computed key finding insights
    insights = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "key_finding",
        )
        .order_by(ProjectInsight.importance.desc(), ProjectInsight.created_at.desc())
        .all()
    )

    if insights:
        # Filter to only include findings from tagged files
        filtered_results = []
        for ins in insights:
            source = (ins.extra_data or {}).get("source")
            if source and source in tagged_filenames:
                filtered_results.append({
                    "id": ins.id,
                    "content": ins.content,
                    "chunk_type": (ins.extra_data or {}).get("chunk_type", "text"),
                    "section_heading": ins.title or (ins.extra_data or {}).get("section_heading"),
                    "page": (ins.extra_data or {}).get("page"),
                    "source": source,
                    "source_excerpt": (ins.extra_data or {}).get("source_excerpt", ""),
                })
        return filtered_results, "ready"

    return [], "ready"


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
                    "source": (ins.extra_data or {}).get("source"),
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
                    "source": source,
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
    category_items = {}
    for ins in insights:
        cat = ins.category
        if cat not in category_items:
            category_items[cat] = []

        metadata = ins.extra_data or {}
        category_items[cat].append(
            {
                "id": ins.id,
                "title": ins.title or f"{cat.title()} Finding",
                "content": ins.content,
                "source": metadata.get("source"),
                "page": metadata.get("start_page"),
                "importance": ins.importance or "medium",
                "tags": metadata.get("tags", []),
            }
        )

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
    vectorizer = get_vectorizer()
    chroma_client = get_chroma_client()

    raw_chunks = _search_chunks(
        project_id,
        [question],
        chroma_client,
        vectorizer,
        n_results=12,
    )

    section_chunks = _filter_chunks_by_section(raw_chunks, section)
    if not section_chunks:
        return (
            "I could not find sources for that section yet. Try another section or upload more documents.",
            [],
        )

    top_chunks = section_chunks[:10]
    context = build_context_from_chunks(top_chunks)
    llm = get_llm_client()

    prompt = (
        "You are a pharma diligence analyst. Answer the user question using only the "
        "document excerpts. If the answer is not present, say you could not find it in the "
        "current section sources. Keep the answer concise and factual.\n\n"
        f"QUESTION: {question}\n\n"
        f"DOCUMENT EXCERPTS:\n{context}\n"
    )

    answer = (llm.generate(prompt) or "").strip()
    if not answer:
        answer = (
            "I could not find enough information in the selected section to answer that question."
        )

    citations = _build_citations(top_chunks)
    return answer, citations
