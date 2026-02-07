"""Decision Engine — computes Bayesian POS, multi-dimensional risk,
regulatory readiness, and explainability from ProjectInsight rows."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from sqlalchemy.orm import Session

from app.db.schema import ProjectInsight

# ── Constants ──────────────────────────────────────────────────────────────

ALL_CATEGORIES = {"clinical", "regulatory", "manufacturing", "ip", "commercial", "strategic", "risk", "molecule"}

RISK_DIMENSIONS = ["clinical", "regulatory", "cmc", "commercial", "ip"]
RISK_WEIGHTS = {"clinical": 0.30, "regulatory": 0.25, "cmc": 0.15, "commercial": 0.15, "ip": 0.15}

MILESTONE_POINTS = {
    "pre_ind_meeting": 15,
    "ind_cleared": 20,
    "fast_track": 15,
    "orphan_drug": 15,
    "breakthrough_therapy": 15,
    "eop2_meeting": 15,
    "pivotal_aligned": 15,
    "cmc_validation": 10,
    "nda_bla_prep": 10,
}

PHASE_MILESTONES = {
    "Phase 1": {"pre_ind_meeting", "ind_cleared", "fast_track", "orphan_drug", "breakthrough_therapy"},
    "Phase 2": {"pre_ind_meeting", "ind_cleared", "fast_track", "orphan_drug", "breakthrough_therapy", "eop2_meeting"},
    "Phase 3": set(MILESTONE_POINTS.keys()),
    "NDA/BLA": set(MILESTONE_POINTS.keys()),
}

BASE_RATES = {
    "Phase 1": 0.113,
    "Phase 2": 0.180,
    "Phase 3": 0.58,
    "NDA/BLA": 0.90,
}

PHASE_TRANSITIONS = {
    "Phase 1": [
        ("Phase 1 -> Phase 2", 0.63),
        ("Phase 2 -> Phase 3", 0.31),
        ("Phase 3 -> Approval", 0.58),
    ],
    "Phase 2": [
        ("Phase 2 -> Phase 3", 0.31),
        ("Phase 3 -> Approval", 0.58),
    ],
    "Phase 3": [
        ("Phase 3 -> Approval", 0.58),
    ],
    "NDA/BLA": [
        ("NDA/BLA -> Approval", 0.90),
    ],
}


# ── Dataclasses ────────────────────────────────────────────────────────────

@dataclass
class Signal:
    dimension: str  # clinical, regulatory, cmc, commercial, ip
    direction: str  # positive, negative
    strength: float  # severity_weight * evidence_confidence
    source_insight_id: int
    description: str
    likelihood_ratio: float


@dataclass
class FeatureVector:
    project_id: int
    current_phase: str = "Phase 1"
    molecule_name: str = ""
    indication: str = ""
    is_novel_moa: bool = False
    signals: list[Signal] = field(default_factory=list)
    milestones_achieved: dict[str, bool] = field(default_factory=dict)
    category_coverage: set[str] = field(default_factory=set)
    total_insight_count: int = 0


@dataclass
class RiskDimensionScore:
    dimension: str
    score: float
    confidence: float
    top_drivers: list[dict]


@dataclass
class POSDriver:
    description: str
    lr: float
    source_insight_id: int | None = None


@dataclass
class POSResult:
    overall_pos: float
    phase_pos: dict[str, float]
    base_rate: float
    positive_drivers: list[POSDriver]
    negative_drivers: list[POSDriver]


# ── Step 1: Feature Vector Builder ─────────────────────────────────────────

def _normalize_phase(raw: str) -> str:
    """Normalize phase strings like 'Phase I', 'phase 2', 'Ph. III' to 'Phase 1', etc."""
    if not raw:
        return "Phase 1"
    s = raw.strip()
    roman = {"i": "1", "ii": "2", "iii": "3", "iv": "4"}
    m = re.search(r"phase\s*([iv]+|\d)", s, re.IGNORECASE)
    if m:
        val = m.group(1).lower()
        num = roman.get(val, val)
        return f"Phase {num}"
    if re.search(r"NDA|BLA", s, re.IGNORECASE):
        return "NDA/BLA"
    return "Phase 1"


def _severity_weight(importance: str | None) -> float:
    return {"high": 3.0, "medium": 2.0, "low": 1.0}.get((importance or "").lower(), 2.0)


def _has_evidence(extra: dict | None) -> float:
    if not extra:
        return 0.6
    if extra.get("evidence_quotes") or extra.get("source") or extra.get("page"):
        return 1.0
    return 0.6


def _map_risk_dimension(title: str) -> str:
    t = (title or "").lower()
    if any(k in t for k in ("safety", "adverse", "toxicity")):
        return "clinical"
    if "regulatory" in t:
        return "regulatory"
    if any(k in t for k in ("manufacturing", "cmc", "supply")):
        return "cmc"
    if any(k in t for k in ("commercial", "market", "competition")):
        return "commercial"
    if any(k in t for k in ("patent", "ip", "exclusivity")):
        return "ip"
    return "clinical"


def build_feature_vector(db: Session, project_id: int) -> FeatureVector:
    insights = db.query(ProjectInsight).filter(ProjectInsight.project_id == project_id).all()
    fv = FeatureVector(project_id=project_id)
    fv.total_insight_count = len(insights)

    for ins in insights:
        fv.category_coverage.add(ins.category)
        extra = ins.extra_data or {}

        # ── Molecule ──
        if ins.category == "molecule":
            fv.molecule_name = extra.get("name", "") or fv.molecule_name
            fv.indication = extra.get("indication", "") or fv.indication
            phase_raw = extra.get("phase", "") or ""
            if phase_raw:
                fv.current_phase = _normalize_phase(phase_raw)
            mechanism = (extra.get("mechanism", "") or "").lower()
            if any(kw in mechanism for kw in ("novel", "first-in-class", "first in class")):
                fv.is_novel_moa = True

        # ── Clinical signals ──
        elif ins.category == "clinical":
            content_lower = (ins.content or "").lower()
            stat_sig = (extra.get("statistical_significance", "") or "").lower()
            result_txt = (extra.get("result", "") or "").lower()
            endpoint = (extra.get("endpoint", "") or "").lower()
            pop = extra.get("patient_population", "")

            if any(k in stat_sig + result_txt for k in ("significant", "p<", "met primary")):
                fv.signals.append(Signal(
                    dimension="clinical", direction="positive", strength=3.0,
                    source_insight_id=ins.id,
                    description="Strong efficacy signal (statistical significance)",
                    likelihood_ratio=1.8,
                ))

            if any(k in endpoint for k in ("biomarker", "surrogate", "ctdna", "pd-l1")):
                fv.signals.append(Signal(
                    dimension="clinical", direction="positive", strength=2.0,
                    source_insight_id=ins.id,
                    description="Biomarker-driven endpoint strategy",
                    likelihood_ratio=1.3,
                ))

            # Small sample
            if pop:
                nums = re.findall(r"\d+", str(pop))
                if nums and int(nums[0]) < 50:
                    fv.signals.append(Signal(
                        dimension="clinical", direction="negative", strength=1.5,
                        source_insight_id=ins.id,
                        description=f"Small sample size ({nums[0]} patients)",
                        likelihood_ratio=0.8,
                    ))

            # Safety concern
            if any(k in content_lower for k in ("safety concern", "adverse event", "grade 3", "grade 4",
                                                  "serious adverse", "dose-limiting", "toxicity")):
                fv.signals.append(Signal(
                    dimension="clinical", direction="negative", strength=2.5,
                    source_insight_id=ins.id,
                    description="Safety signal identified",
                    likelihood_ratio=0.6,
                ))

        # ── Risk signals ──
        elif ins.category == "risk":
            dim = _map_risk_dimension(ins.title)
            sev = _severity_weight(ins.importance)
            ev = _has_evidence(extra)
            fv.signals.append(Signal(
                dimension=dim, direction="negative", strength=sev * ev,
                source_insight_id=ins.id,
                description=ins.title or ins.content[:80],
                likelihood_ratio=max(0.4, 1.0 - (sev * ev) / 6),
            ))

        # ── Regulatory milestones ──
        elif ins.category == "regulatory":
            text = ((ins.content or "") + " " + " ".join(extra.get("tags", []))).lower()
            if re.search(r"pre.?ind", text):
                fv.milestones_achieved["pre_ind_meeting"] = True
            if re.search(r"ind", text) and re.search(r"cleared|accepted|filed", text):
                fv.milestones_achieved["ind_cleared"] = True
            if "fast track" in text:
                fv.milestones_achieved["fast_track"] = True
                fv.signals.append(Signal(
                    dimension="regulatory", direction="positive", strength=2.0,
                    source_insight_id=ins.id,
                    description="Fast Track designation",
                    likelihood_ratio=1.5,
                ))
            if "orphan" in text:
                fv.milestones_achieved["orphan_drug"] = True
                fv.signals.append(Signal(
                    dimension="regulatory", direction="positive", strength=2.0,
                    source_insight_id=ins.id,
                    description="Orphan Drug designation",
                    likelihood_ratio=1.5,
                ))
            if "breakthrough" in text:
                fv.milestones_achieved["breakthrough_therapy"] = True
                fv.signals.append(Signal(
                    dimension="regulatory", direction="positive", strength=2.5,
                    source_insight_id=ins.id,
                    description="Breakthrough Therapy designation",
                    likelihood_ratio=1.5,
                ))
            if re.search(r"end.?of.?phase.?2|eop2", text):
                fv.milestones_achieved["eop2_meeting"] = True
            if re.search(r"pivotal", text) and re.search(r"agreed|aligned|design", text):
                fv.milestones_achieved["pivotal_aligned"] = True
            if re.search(r"nda|bla", text) and re.search(r"prep|filing|submit", text):
                fv.milestones_achieved["nda_bla_prep"] = True

        # ── Manufacturing milestones ──
        elif ins.category == "manufacturing":
            text = (ins.content or "").lower()
            if re.search(r"cmc validation|process validation|commercial.scale", text):
                fv.milestones_achieved["cmc_validation"] = True

    return fv


# ── Step 2: Risk Scoring ──────────────────────────────────────────────────

def compute_risk_scores(features: FeatureVector) -> tuple[list[RiskDimensionScore], float]:
    scores = []
    for dim in RISK_DIMENSIONS:
        dim_signals = [s for s in features.signals if s.dimension == dim]
        if not dim_signals:
            scores.append(RiskDimensionScore(dimension=dim, score=0, confidence=0, top_drivers=[]))
            continue
        raw = sum(s.strength for s in dim_signals) / len(dim_signals)
        score = min(raw * 100 / 3, 100)
        confidence = min(len(dim_signals) / 3, 1.0)
        top = sorted(dim_signals, key=lambda s: s.strength, reverse=True)[:3]
        top_drivers = [{"description": s.description, "strength": s.strength, "source_insight_id": s.source_insight_id} for s in top]
        scores.append(RiskDimensionScore(dimension=dim, score=round(score, 1), confidence=round(confidence, 2), top_drivers=top_drivers))

    # Overall risk
    num = sum(s.score * RISK_WEIGHTS[s.dimension] * s.confidence for s in scores)
    den = sum(RISK_WEIGHTS[s.dimension] * max(s.confidence, 0.1) for s in scores)
    overall = round(num / den, 1) if den > 0 else 0
    return scores, overall


# ── Step 3: Regulatory Readiness ──────────────────────────────────────────

def compute_regulatory_readiness(features: FeatureVector) -> tuple[float, dict[str, bool]]:
    phase = features.current_phase
    applicable = PHASE_MILESTONES.get(phase, PHASE_MILESTONES["Phase 1"])
    max_points = sum(MILESTONE_POINTS[m] for m in applicable)

    all_milestones = {m: features.milestones_achieved.get(m, False) for m in MILESTONE_POINTS}
    achieved_points = sum(MILESTONE_POINTS[m] for m in applicable if all_milestones.get(m, False))

    score = min((achieved_points / max_points) * 100, 100) if max_points > 0 else 0
    return round(score, 1), all_milestones


# ── Step 4: Bayesian POS ─────────────────────────────────────────────────

def _slider_to_lr(value: int) -> float:
    """Map slider 0-100 to likelihood ratio 0.5-2.0 (50=neutral=1.0)."""
    if value <= 50:
        return 0.5 + (value / 50) * 0.5  # 0->0.5, 50->1.0
    return 1.0 + ((value - 50) / 50) * 1.0  # 50->1.0, 100->2.0


def compute_probability_of_success(
    features: FeatureVector,
    overrides: dict | None = None,
) -> POSResult:
    overrides = overrides or {}
    phase = features.current_phase
    base_rate = BASE_RATES.get(phase, BASE_RATES["Phase 1"])

    all_drivers: list[POSDriver] = []

    # Collect LRs from signals (deduplicate by picking strongest per description prefix)
    seen_descriptions: set[str] = set()
    for sig in features.signals:
        key = sig.description[:30]
        if key in seen_descriptions:
            continue
        seen_descriptions.add(key)
        all_drivers.append(POSDriver(description=sig.description, lr=sig.likelihood_ratio, source_insight_id=sig.source_insight_id))

    # Novel MOA
    if features.is_novel_moa:
        lr = 0.7 if phase in ("Phase 1", "Phase 2") else 1.4
        all_drivers.append(POSDriver(description="Novel mechanism of action", lr=lr))

    # Slider overrides
    for slider_key, slider_label in [
        ("efficacy_confidence", "Efficacy confidence adjustment"),
        ("safety_confidence", "Safety confidence adjustment"),
        ("regulatory_confidence", "Regulatory confidence adjustment"),
        ("commercial_confidence", "Commercial confidence adjustment"),
    ]:
        val = overrides.get(slider_key)
        if val is not None and val != 50:
            lr = _slider_to_lr(int(val))
            all_drivers.append(POSDriver(description=slider_label, lr=lr))

    # Compute posterior
    prior_odds = base_rate / (1 - base_rate) if base_rate < 1 else 99
    posterior_odds = prior_odds
    for d in all_drivers:
        posterior_odds *= d.lr

    overall_pos = posterior_odds / (1 + posterior_odds) * 100
    overall_pos = max(2, min(98, round(overall_pos, 1)))

    # Phase comparison
    transitions = PHASE_TRANSITIONS.get(phase, PHASE_TRANSITIONS["Phase 1"])
    phase_pos: dict[str, float] = {}
    for label, bench in transitions:
        p_odds = bench / (1 - bench)
        for d in all_drivers:
            p_odds *= d.lr
        p = p_odds / (1 + p_odds) * 100
        phase_pos[label] = max(2, min(98, round(p, 1)))

    positive = sorted([d for d in all_drivers if d.lr > 1], key=lambda d: d.lr, reverse=True)[:5]
    negative = sorted([d for d in all_drivers if d.lr < 1], key=lambda d: d.lr)[:5]

    return POSResult(
        overall_pos=overall_pos,
        phase_pos=phase_pos,
        base_rate=round(base_rate * 100, 1),
        positive_drivers=positive,
        negative_drivers=negative,
    )


# ── Step 5: Decision Summary ─────────────────────────────────────────────

def generate_decision_summary(
    pos: POSResult,
    risk_scores: list[RiskDimensionScore],
    overall_risk: float,
    reg_readiness: float,
    features: FeatureVector,
) -> dict:
    # Headline
    if pos.overall_pos >= 60 and overall_risk < 50:
        headline = "Favorable probability of success with manageable risk profile"
        recommendation = "Proceed — key metrics support continued investment"
    elif pos.overall_pos >= 40:
        headline = "Moderate probability of success with mixed risk signals"
        # Find highest-risk dimensions
        high_dims = [s.dimension.upper() for s in risk_scores if s.score > 50]
        if high_dims:
            recommendation = f"Proceed with caution — address {', '.join(high_dims)} risks"
        else:
            recommendation = "Proceed with caution — monitor risk dimensions closely"
    else:
        headline = "Below-average probability of success with elevated risk"
        recommendation = "Review risk factors before committing additional resources"

    top_positive = [f"{d.description} (LR {d.lr})" for d in pos.positive_drivers[:5]]
    top_negative = [f"{d.description} (LR {d.lr})" for d in pos.negative_drivers[:5]]

    return {
        "headline": headline,
        "recommendation": recommendation,
        "top_positive": top_positive,
        "top_negative": top_negative,
    }


# ── Step 6: Orchestrator ─────────────────────────────────────────────────

def get_decision_support(db: Session, project_id: int, overrides: dict | None = None) -> dict:
    """Main entry point — returns unified decision support data."""
    features = build_feature_vector(db, project_id)

    if features.total_insight_count == 0:
        return {
            "status": "no_data",
            "probability_of_success": None,
            "risk_scores": None,
            "overall_risk_score": None,
            "regulatory_readiness": None,
            "regulatory_milestones": None,
            "data_completeness": None,
            "decision_summary": None,
            "phase_comparison": None,
        }

    risk_scores, overall_risk = compute_risk_scores(features)
    reg_readiness, milestones = compute_regulatory_readiness(features)
    pos = compute_probability_of_success(features, overrides)
    summary = generate_decision_summary(pos, risk_scores, overall_risk, reg_readiness, features)
    data_completeness = round(len(features.category_coverage & ALL_CATEGORIES) / len(ALL_CATEGORIES) * 100, 1)

    # Phase comparison list
    transitions = PHASE_TRANSITIONS.get(features.current_phase, PHASE_TRANSITIONS["Phase 1"])
    phase_comparison = []
    for label, bench in transitions:
        phase_comparison.append({
            "phase": label,
            "project_rate": pos.phase_pos.get(label, 0),
            "industry_benchmark": round(bench * 100, 1),
        })

    return {
        "status": "ready",
        "probability_of_success": {
            "overall_pos": pos.overall_pos,
            "phase_pos": pos.phase_pos,
            "base_rate": pos.base_rate,
            "positive_drivers": [{"description": d.description, "lr": d.lr, "source_insight_id": d.source_insight_id} for d in pos.positive_drivers],
            "negative_drivers": [{"description": d.description, "lr": d.lr, "source_insight_id": d.source_insight_id} for d in pos.negative_drivers],
        },
        "risk_scores": [
            {
                "dimension": s.dimension,
                "score": s.score,
                "confidence": s.confidence,
                "top_drivers": s.top_drivers,
            }
            for s in risk_scores
        ],
        "overall_risk_score": overall_risk,
        "regulatory_readiness": reg_readiness,
        "regulatory_milestones": milestones,
        "data_completeness": data_completeness,
        "decision_summary": summary,
        "phase_comparison": phase_comparison,
    }
