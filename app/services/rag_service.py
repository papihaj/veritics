import json
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import ALLOW_UNVERIFIED_COMPETITIVE_SOURCES, CREDIBLE_SOURCES
from app.db.schema import Chunk, ProjectInsight
from app.extraction.vectorizer import Vectorizer, get_vectorizer
from app.intelligence.grounding import (
    build_chunk_lookup,
    filter_grounded_items,
)
from app.intelligence.llm_client import (
    CLINICAL_EXTRACTION_PROMPT,
    KEY_FINDINGS_SUMMARY_PROMPT,
    MOLECULE_EXTRACTION_PROMPT,
    RISK_EXTRACTION_PROMPT,
    STRATEGIC_EXTRACTION_PROMPT,
    build_context_from_chunks,
    get_llm_client,
)
from app.models.chroma_client import ChromaClient, get_chroma_client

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


# ---------------------------------------------------------------------------
# Shared helper
# ---------------------------------------------------------------------------
def _search_chunks(
    project_id: int,
    queries: list[str],
    chroma_client: ChromaClient,
    vectorizer: Vectorizer,
    n_results: int = 5,
) -> list[dict[str, Any]]:
    """Run multiple semantic queries, deduplicate, and sort by relevance."""
    chunks: list[dict[str, Any]] = []
    seen_ids: set = set()

    # Batch-embed all queries at once instead of one-by-one
    query_embeddings = vectorizer.embed_batch(queries, batch_size=len(queries), show_progress=False)

    for query_embedding in query_embeddings:
        results = chroma_client.search(
            query_embedding=query_embedding,
            n_results=n_results,
            where={"project_id": str(project_id)},
        )

        if results["ids"] and len(results["ids"]) > 0:
            for i in range(len(results["ids"][0])):
                chunk_id = results["ids"][0][i]
                if chunk_id not in seen_ids:
                    seen_ids.add(chunk_id)
                    chunks.append(
                        {
                            "id": chunk_id,
                            "content": results["documents"][0][i],
                            "metadata": results["metadatas"][0][i],
                            "distance": results["distances"][0][i],
                        }
                    )

    chunks.sort(key=lambda x: x["distance"])
    return chunks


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


# ---------------------------------------------------------------------------
# Public API – one function per analysis endpoint
# ---------------------------------------------------------------------------
def get_key_findings(db: Session, project_id: int) -> list[dict[str, Any]]:
    """Return LLM-summarized key findings for a project."""
    chunks = (
        db.query(Chunk)
        .filter(
            Chunk.project_id == project_id,
            Chunk.is_key_finding == True,  # noqa: E712
        )
        .all()
    )

    if not chunks:
        return []

    # Prepare items for summarization
    raw_items: list[dict[str, Any]] = []
    for c in chunks:
        metadata = c.chunk_metadata or {}
        raw_items.append(
            {
                "id": c.id,
                "content": c.content[:2000],
                "section_heading": metadata.get("section_heading"),
                "page": metadata.get("start_page"),
                "source": metadata.get("source"),
            }
        )

    # Summarize in small batches to keep prompts compact
    llm = get_llm_client()
    summaries: dict[int, str] = {}
    batch_size = 6

    for i in range(0, len(raw_items), batch_size):
        batch = raw_items[i : i + batch_size]
        items_json = json.dumps(batch, ensure_ascii=True)
        extracted = llm.generate_json(
            KEY_FINDINGS_SUMMARY_PROMPT.format(items_json=items_json),
            system_prompt=(
                "You are a pharma diligence analyst. Summarize findings clearly and accurately."
            ),
        )

        items = extracted.get("items", [])
        if not items and isinstance(extracted, dict):
            items = extracted.get("summaries", [])

        for item in items:
            try:
                item_id = int(item.get("id"))
            except (TypeError, ValueError):
                continue
            summary = (item.get("summary") or "").strip()
            if summary:
                summaries[item_id] = summary

    return [
        {
            "id": c.id,
            "content": summaries.get(c.id, c.content[:500]),
            "chunk_type": c.chunk_type,
            "section_heading": (c.chunk_metadata or {}).get("section_heading"),
            "page": (c.chunk_metadata or {}).get("start_page"),
            "source": (c.chunk_metadata or {}).get("source"),
            "source_excerpt": c.content[:500],
        }
        for c in chunks
    ]


def get_risks(db: Session, project_id: int) -> list[dict[str, Any]]:
    """Return risks from stored insights, falling back to on-demand RAG extraction."""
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
        return [
            {
                "id": ins.id,
                "content": ins.content,
                "category": ins.title or "General",
                "severity": (ins.importance or "medium").title(),
                "evidence": (ins.extra_data or {}).get("evidence"),
                "mitigation": (ins.extra_data or {}).get("mitigation"),
                "source": (ins.extra_data or {}).get("source"),
                "evidence_quotes": (ins.extra_data or {}).get("evidence_quotes", []),
                "source_chunk_ids": (ins.extra_data or {}).get("source_chunk_ids", []),
            }
            for ins in insights
        ]

    # --- fallback: on-demand RAG extraction ---
    vectorizer = get_vectorizer()
    chroma_client = get_chroma_client()

    risk_chunks = _search_chunks(
        project_id,
        [
            "What are the safety risks and adverse events?",
            "What regulatory risks exist?",
            "What clinical development risks are present?",
        ],
        chroma_client,
        vectorizer,
    )

    if not risk_chunks:
        return []

    top_chunks = risk_chunks[:15]
    context = build_context_from_chunks(top_chunks)
    llm = get_llm_client()

    extracted_data = llm.generate_json(
        RISK_EXTRACTION_PROMPT.format(context=context),
        system_prompt="You are a pharmaceutical risk analyst. Identify and clearly describe risks.",
    )

    grounded_risks = filter_grounded_items(
        extracted_data.get("risks", []),
        top_chunks,
    )

    # Store extracted risks for future requests (avoid repeated LLM calls)
    source_filename = top_chunks[0]["metadata"].get("source") if top_chunks else None
    for risk in grounded_risks[:10]:
        content = risk.get("description", "")
        if not content:
            continue
        insight = ProjectInsight(
            project_id=project_id,
            category="risk",
            insight_type="finding",
            title=risk.get("category", "Risk Finding")[:500],
            content=content,
            importance=risk.get("severity", "medium").lower(),
            extra_data={
                "evidence": risk.get("evidence"),
                "mitigation": risk.get("mitigation"),
                "source": source_filename,
                "evidence_quotes": risk.get("evidence_quotes", []),
                "source_chunk_ids": risk.get("source_chunk_ids", []),
            },
        )
        db.add(insight)

    try:
        db.commit()
    except Exception:
        db.rollback()

    return [
        {
            "id": idx + 1,
            "content": risk.get("description", ""),
            "category": risk.get("category", "General"),
            "severity": risk.get("severity", "Medium"),
            "evidence": risk.get("evidence"),
            "mitigation": risk.get("mitigation"),
            "source": source_filename,
            "evidence_quotes": risk.get("evidence_quotes", []),
            "source_chunk_ids": risk.get("source_chunk_ids", []),
        }
        for idx, risk in enumerate(grounded_risks)
    ]


def get_molecule_data(db: Session, project_id: int) -> dict[str, Any] | None:
    """Return molecule/drug data from stored insights, falling back to on-demand RAG."""
    # First check for stored molecule insights
    insight = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "molecule",
        )
        .first()
    )

    if insight and insight.extra_data:
        extra = insight.extra_data
        return {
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
        }

    # --- fallback: on-demand RAG extraction ---
    vectorizer = get_vectorizer()
    chroma_client = get_chroma_client()

    molecule_chunks = _search_chunks(
        project_id,
        [
            "What is the name and mechanism of action of the drug or molecule?",
            "What is the biological target and how does the compound interact with it?",
            "What disease or condition is this drug being developed to treat?",
            "What is the chemical structure, formulation, or drug class?",
            "What clinical development phase is this molecule in?",
        ],
        chroma_client,
        vectorizer,
    )

    if not molecule_chunks:
        return None

    top_chunks = molecule_chunks[:15]
    context = build_context_from_chunks(top_chunks)
    llm = get_llm_client()

    extracted_data = llm.generate_json(
        MOLECULE_EXTRACTION_PROMPT.format(context=context),
        system_prompt=(
            "You are an expert pharmaceutical analyst. Extract accurate information "
            "from documents. Only include information that is explicitly stated."
        ),
    )

    chunk_lookup = build_chunk_lookup(top_chunks)
    source_chunk_ids = extracted_data.get("source_chunk_ids") or []
    if isinstance(source_chunk_ids, str):
        source_chunk_ids = [source_chunk_ids]

    evidence_quotes = extracted_data.get("evidence_quotes") or []
    if isinstance(evidence_quotes, str):
        evidence_quotes = [evidence_quotes]

    # Relaxed gating: allow missing evidence quotes and fallback to top chunks if IDs missing.
    if not source_chunk_ids:
        source_chunk_ids = [c["id"] for c in top_chunks if c.get("id")]

    if not source_chunk_ids or any(cid not in chunk_lookup for cid in source_chunk_ids):
        return None

    molecule_result = {
        "name": extracted_data.get("name"),
        "mechanism": extracted_data.get("mechanism_of_action"),
        "target": extracted_data.get("target"),
        "indication": extracted_data.get("indication"),
        "phase": extracted_data.get("phase"),
        "chemical_class": extracted_data.get("chemical_class"),
        "route_of_administration": extracted_data.get("route_of_administration"),
        "key_findings": extracted_data.get("key_findings", []),
        "evidence_quotes": evidence_quotes,
        "source_chunk_ids": source_chunk_ids,
        "chunks": [
            {
                "content": chunk["content"][:500],
                "section": chunk["metadata"].get("section_heading"),
                "page": chunk["metadata"].get("start_page"),
                "source": chunk["metadata"].get("source"),
            }
            for chunk in top_chunks[:5]
        ],
    }

    # Store extracted molecule data for future requests (avoid repeated LLM calls)
    insight = ProjectInsight(
        project_id=project_id,
        category="molecule",
        insight_type="extraction",
        title=molecule_result.get("name", "Molecule Data") or "Molecule Data",
        content=molecule_result.get("mechanism") or molecule_result.get("name") or "Molecule",
        importance="high",
        extra_data={
            "name": molecule_result["name"],
            "mechanism": molecule_result["mechanism"],
            "target": molecule_result["target"],
            "indication": molecule_result["indication"],
            "phase": molecule_result["phase"],
            "chemical_class": molecule_result["chemical_class"],
            "route_of_administration": molecule_result["route_of_administration"],
            "key_findings": molecule_result["key_findings"],
            "evidence_quotes": molecule_result["evidence_quotes"],
            "source_chunk_ids": molecule_result["source_chunk_ids"],
        },
    )
    db.add(insight)

    try:
        db.commit()
    except Exception:
        db.rollback()

    return molecule_result


def get_clinical_highlights(db: Session, project_id: int) -> list[dict[str, Any]]:
    """Return clinical highlights from stored insights, falling back to on-demand RAG."""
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
        return [
            {
                "id": ins.id,
                "content": ins.content,
                "title": ins.title,
                "trial_phase": (ins.extra_data or {}).get("trial_phase"),
                "endpoint": (ins.extra_data or {}).get("endpoint"),
                "result": (ins.extra_data or {}).get("result"),
                "statistical_significance": (ins.extra_data or {}).get("statistical_significance"),
                "patient_population": (ins.extra_data or {}).get("patient_population"),
                "source": (ins.extra_data or {}).get("source"),
                "evidence_quotes": (ins.extra_data or {}).get("evidence_quotes", []),
                "source_chunk_ids": (ins.extra_data or {}).get("source_chunk_ids", []),
            }
            for ins in insights
        ]

    # --- fallback: on-demand RAG extraction ---
    vectorizer = get_vectorizer()
    chroma_client = get_chroma_client()

    clinical_chunks = _search_chunks(
        project_id,
        [
            "What were the primary and secondary endpoints of the clinical trial?",
            "What efficacy results were observed in the clinical study?",
            "What safety data and adverse events were reported?",
        ],
        chroma_client,
        vectorizer,
    )

    if not clinical_chunks:
        return []

    top_chunks = clinical_chunks[:15]
    context = build_context_from_chunks(top_chunks)
    llm = get_llm_client()

    extracted_data = llm.generate_json(
        CLINICAL_EXTRACTION_PROMPT.format(context=context),
        system_prompt=(
            "You are a clinical trials expert. Extract and summarize clinical "
            "information clearly. Transform raw data into readable insights."
        ),
    )

    # Handle different possible response formats
    highlights = extracted_data.get("highlights", [])
    if not highlights and isinstance(extracted_data, dict):
        # Try alternative keys the LLM might use
        highlights = extracted_data.get("clinical_highlights", [])
        if not highlights:
            highlights = extracted_data.get("items", [])

    # Use non-strict mode since this is from the source document
    grounded_highlights = filter_grounded_items(
        highlights,
        top_chunks,
        strict_quote_matching=False,
    )

    # Store the extracted highlights for future requests (avoid repeated LLM calls)
    source_filename = top_chunks[0]["metadata"].get("source") if top_chunks else None
    for h in grounded_highlights[:10]:
        content = h.get("content", "")
        if not content:
            continue
        insight = ProjectInsight(
            project_id=project_id,
            category="clinical",
            insight_type="highlight",
            title=h.get("title", "Clinical Finding")[:500],
            content=content,
            importance="medium",
            extra_data={
                "trial_phase": h.get("trial_phase"),
                "endpoint": h.get("endpoint_type"),
                "result": h.get("result"),
                "statistical_significance": h.get("statistical_significance"),
                "patient_population": h.get("patient_population"),
                "source": source_filename,
                "evidence_quotes": h.get("evidence_quotes", []),
                "source_chunk_ids": h.get("source_chunk_ids", []),
            },
        )
        db.add(insight)

    try:
        db.commit()
    except Exception:
        db.rollback()

    return [
        {
            "id": idx + 1,
            "content": h.get("content", ""),
            "title": h.get("title"),
            "trial_phase": h.get("trial_phase"),
            "endpoint": h.get("endpoint_type"),
            "result": h.get("result"),
            "statistical_significance": h.get("statistical_significance"),
            "patient_population": h.get("patient_population"),
            "source": source_filename,
            "evidence_quotes": h.get("evidence_quotes", []),
            "source_chunk_ids": h.get("source_chunk_ids", []),
        }
        for idx, h in enumerate(grounded_highlights)
    ]


def get_strategic_highlights(db: Session, project_id: int) -> list[dict[str, Any]]:
    """Return strategic highlights from stored insights, falling back to on-demand RAG."""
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
        return [
            {
                "id": ins.id,
                "content": ins.content,
                "category": ins.title or "General",
                "importance": (ins.importance or "medium").title(),
                "actionable_insight": (ins.extra_data or {}).get("actionable_insight"),
                "source": (ins.extra_data or {}).get("source"),
                "evidence_quotes": (ins.extra_data or {}).get("evidence_quotes", []),
                "source_chunk_ids": (ins.extra_data or {}).get("source_chunk_ids", []),
            }
            for ins in insights
        ]

    # --- fallback: on-demand RAG extraction ---
    vectorizer = get_vectorizer()
    chroma_client = get_chroma_client()

    strategic_chunks = _search_chunks(
        project_id,
        [
            "What is the market opportunity and commercial potential for this drug?",
            "Who are the main competitors and what is the competitive differentiation?",
            "What is the regulatory strategy and pathway to approval?",
            "Are there any partnership or licensing opportunities mentioned?",
            "What is the intellectual property and patent status?",
            "What are the key commercial considerations and market access factors?",
        ],
        chroma_client,
        vectorizer,
    )

    if not strategic_chunks:
        return []

    top_chunks = strategic_chunks[:20]
    context = build_context_from_chunks(top_chunks)
    llm = get_llm_client()

    extracted_data = llm.generate_json(
        STRATEGIC_EXTRACTION_PROMPT.format(context=context),
        system_prompt=(
            "You are a biotech strategy consultant. Extract strategic business "
            "insights from documents. Focus on actionable intelligence for investment decisions."
        ),
    )

    # Handle different possible response formats
    highlights = extracted_data.get("highlights", [])
    if not highlights and isinstance(extracted_data, dict):
        # Try alternative keys the LLM might use
        highlights = extracted_data.get("strategic_highlights", [])
        if not highlights:
            highlights = extracted_data.get("items", [])

    grounded_highlights = filter_grounded_items(
        highlights,
        top_chunks,
        require_credible_sources=True,
        credible_sources=CREDIBLE_SOURCES,
        allow_unverified_sources=ALLOW_UNVERIFIED_COMPETITIVE_SOURCES,
    )

    # Store extracted highlights for future requests (avoid repeated LLM calls)
    source_filename = top_chunks[0]["metadata"].get("source") if top_chunks else None
    for h in grounded_highlights[:10]:
        content = h.get("content", "")
        if not content:
            continue
        insight = ProjectInsight(
            project_id=project_id,
            category="strategic",
            insight_type="highlight",
            title=h.get("category", "Strategic Finding")[:500],
            content=content,
            importance=h.get("importance", "medium").lower(),
            extra_data={
                "actionable_insight": h.get("actionable_insight"),
                "source": source_filename,
                "evidence_quotes": h.get("evidence_quotes", []),
                "source_chunk_ids": h.get("source_chunk_ids", []),
            },
        )
        db.add(insight)

    try:
        db.commit()
    except Exception:
        db.rollback()

    return [
        {
            "id": idx + 1,
            "content": h.get("content", ""),
            "category": h.get("category", "General"),
            "importance": h.get("importance", "Medium"),
            "actionable_insight": h.get("actionable_insight"),
            "source": source_filename,
            "evidence_quotes": h.get("evidence_quotes", []),
            "source_chunk_ids": h.get("source_chunk_ids", []),
        }
        for idx, h in enumerate(grounded_highlights)
    ]


def get_asset_sections(db: Session, project_id: int) -> list[dict[str, Any]]:
    """Return pre-extracted insights grouped by asset category."""
    insights = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category.in_(ASSET_CATEGORY_INFO.keys()),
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

    return [
        {
            "category": info["name"],
            "description": info["description"],
            "items": category_items[cat_key][:20],
            "total_count": len(category_items[cat_key]),
        }
        for cat_key, info in ASSET_CATEGORY_INFO.items()
        if cat_key in category_items and category_items[cat_key]
    ]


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
