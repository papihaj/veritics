"""Competitive benchmarking orchestrator using NCBI and ClinicalTrials.gov data."""

import logging
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.schema import Document, ProjectFile, ProjectInsight
from app.services import ncbi_service

logger = logging.getLogger(__name__)

ALL_CATEGORIES = [
    "clinical",
    "regulatory",
    "manufacturing",
    "ip",
    "commercial",
    "strategic",
    "risk",
    "molecule",
]


def _get_earliest_document_date(db: Session, project_id: int):
    """Return the earliest document_date across all files in a project, or None."""
    result = (
        db.query(func.min(Document.document_date))
        .join(ProjectFile, ProjectFile.document_id == Document.id)
        .filter(
            ProjectFile.project_id == project_id,
            Document.document_date.isnot(None),
        )
        .scalar()
    )
    return result


def _get_molecule_context(db: Session, project_id: int) -> dict[str, Any] | None:
    """Read the molecule insight to extract indication, mechanism, phase."""
    insight = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "molecule",
        )
        .first()
    )
    if not insight or not insight.extra_data:
        return None

    extra = insight.extra_data
    return {
        "name": extra.get("name"),
        "indication": extra.get("indication"),
        "mechanism": extra.get("mechanism"),
        "phase": extra.get("phase"),
        "target": extra.get("target"),
    }


async def get_competitive_benchmarks(
    db: Session, project_id: int
) -> dict[str, Any]:
    """Return NCBI competitive benchmarking data for a project.

    Caches results in ProjectInsight with category='benchmark'.
    """
    # Determine date ceiling from project documents
    doc_date = _get_earliest_document_date(db, project_id)
    max_date = doc_date.date() if doc_date else None

    # Check cache first
    cached = (
        db.query(ProjectInsight)
        .filter(
            ProjectInsight.project_id == project_id,
            ProjectInsight.category == "benchmark",
        )
        .first()
    )
    if cached and cached.extra_data:
        articles = cached.extra_data.get("pubmed_articles", [])
        trials = cached.extra_data.get("clinical_trials", [])

        # Post-filter cached results by document date
        if max_date:
            max_year = max_date.year
            articles = [
                a for a in articles
                if not a.get("year") or int(a["year"]) <= max_year
            ]
            trials = [
                t for t in trials
                if not t.get("start_date") or int(str(t["start_date"])[:4]) <= max_year
            ]

        return {
            "status": "ready",
            "pubmed_articles": articles,
            "clinical_trials": trials,
            "molecule_context": cached.extra_data.get("molecule_context"),
        }

    # Get molecule context
    mol = _get_molecule_context(db, project_id)
    if not mol or not mol.get("indication"):
        return {
            "status": "no_molecule_data",
            "pubmed_articles": [],
            "clinical_trials": [],
            "molecule_context": None,
        }

    # Build search queries — use short, keyword-friendly terms
    indication = mol["indication"]
    # Truncate verbose indication to first phrase
    for sep in [",", " and ", ";"]:
        if sep in indication:
            indication = indication[: indication.index(sep)].strip()
            break
    name = mol.get("name", "")

    # PubMed query: drug name + indication works best
    pubmed_query_parts = []
    if name:
        pubmed_query_parts.append(name)
    pubmed_query_parts.append(indication)
    pubmed_query_parts.append("clinical trial")
    pubmed_query = " ".join(pubmed_query_parts)

    # Fetch from external APIs (filtered by document date)
    pmids = await ncbi_service.search_pubmed(pubmed_query, max_results=10, max_date=max_date)
    articles = await ncbi_service.fetch_article_details(pmids, max_date=max_date)

    trials = await ncbi_service.search_clinical_trials(
        condition=indication,
        intervention=name or None,
        max_results=10,
        max_date=max_date,
    )

    # Only cache when we got actual results
    if articles or trials:
        cache_data = {
            "pubmed_articles": articles,
            "clinical_trials": trials,
            "molecule_context": mol,
        }
        cache_insight = ProjectInsight(
            project_id=project_id,
            category="benchmark",
            insight_type="info",
            title="Competitive Benchmarks",
            content=f"NCBI benchmarks for {indication}",
            importance="medium",
            extra_data=cache_data,
        )
        db.add(cache_insight)
        db.commit()

    return {
        "status": "ready",
        "pubmed_articles": articles,
        "clinical_trials": trials,
        "molecule_context": mol,
    }


def get_decision_metrics(db: Session, project_id: int) -> dict[str, Any]:
    """Compute decision support metrics from stored ProjectInsight rows."""
    insights = (
        db.query(ProjectInsight)
        .filter(ProjectInsight.project_id == project_id)
        .all()
    )

    if not insights:
        return {
            "status": "no_data",
            "risk_score": None,
            "regulatory_readiness": None,
            "data_completeness": None,
            "risk_by_area": [],
        }

    # --- Risk score ---
    weight_map = {"high": 3, "medium": 2, "low": 1}
    risk_insights = [i for i in insights if i.category == "risk"]
    risk_score = None
    risk_by_area: list[dict[str, Any]] = []

    if risk_insights:
        total_weight = sum(weight_map.get(i.importance or "medium", 2) for i in risk_insights)
        max_possible = len(risk_insights) * 3
        risk_score = round((total_weight / max_possible) * 100) if max_possible else 0

        # Group by title/area
        area_scores: dict[str, list[int]] = {}
        for ri in risk_insights:
            area = ri.title or "General"
            area_scores.setdefault(area, []).append(
                weight_map.get(ri.importance or "medium", 2)
            )
        for area, weights in area_scores.items():
            avg = sum(weights) / len(weights)
            score = round((avg / 3) * 100)
            risk_by_area.append({"area": area, "score": score})

    # --- Regulatory readiness ---
    regulatory_insights = [i for i in insights if i.category == "regulatory"]
    regulatory_readiness = min(len(regulatory_insights) * 20, 100) if regulatory_insights else 0

    # --- Data completeness ---
    present_categories = {i.category for i in insights}
    completeness = round((len(present_categories.intersection(ALL_CATEGORIES)) / len(ALL_CATEGORIES)) * 100)

    return {
        "status": "ready",
        "risk_score": risk_score,
        "regulatory_readiness": regulatory_readiness,
        "data_completeness": completeness,
        "risk_by_area": risk_by_area,
    }
