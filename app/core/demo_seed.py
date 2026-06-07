"""Seed the demo account with a pre-populated sample project on first startup."""

from datetime import datetime

_DEMO_EMAIL = "demo@veritics.app"
_DEMO_PROJECT_NAME = "VRT-001 Phase 2b Diligence Package"


def seed_demo_data() -> None:
    """Idempotent: creates demo project + insights if they don't exist yet."""
    from app.db.schema import (
        Document,
        Project,
        ProjectFile,
        ProjectInsight,
        SessionLocal,
        User,
    )

    db = SessionLocal()
    try:
        # Get or create demo user
        user = db.query(User).filter(User.email == _DEMO_EMAIL).first()
        if not user:
            user = User(email=_DEMO_EMAIL, hashed_password="demo-no-password-login-only")
            db.add(user)
            db.commit()
            db.refresh(user)

        # Skip if demo project already exists
        existing = (
            db.query(Project)
            .filter(Project.user_id == str(user.id), Project.name == _DEMO_PROJECT_NAME)
            .first()
        )
        if existing:
            return

        # ── Project ───────────────────────────────────────────────────────────
        project = Project(
            user_id=str(user.id),
            name=_DEMO_PROJECT_NAME,
            description=(
                "Dual GLP-1/GIP receptor agonist for Type 2 Diabetes and obesity. "
                "Promising Phase 2b efficacy data with best-in-class HbA1c reduction."
            ),
            status="active",
            team_members=[
                {"name": "Sarah Chen", "initials": "SC", "email": "schen@example.com"},
                {"name": "Marcus Webb", "initials": "MW", "email": "mwebb@example.com"},
            ],
            created_at=datetime(2025, 11, 14),
        )
        db.add(project)
        db.commit()
        db.refresh(project)

        # ── Document + ProjectFile ────────────────────────────────────────────
        doc = Document(
            filename="VRT-001_Phase2b_Briefing_Package.pdf",
            filepath="demo/VRT-001_Phase2b_Briefing_Package.pdf",
            doc_type="pdf",
            category="Clinical",
            page_count=84,
            document_date=datetime(2025, 9, 3),
            status="processed",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)

        pf = ProjectFile(
            project_id=project.id,
            document_id=doc.id,
            filename="VRT-001_Phase2b_Briefing_Package.pdf",
            s3_key="demo/VRT-001_Phase2b_Briefing_Package.pdf",
            status="completed",
            categories=["Clinical", "Regulatory", "Commercial"],
            uploaded_at=datetime(2025, 11, 14),
            processed_at=datetime(2025, 11, 14),
        )
        db.add(pf)
        db.commit()

        source = "VRT-001_Phase2b_Briefing_Package.pdf"

        # ── Insights ──────────────────────────────────────────────────────────
        insights = [
            # Molecule
            ProjectInsight(
                project_id=project.id,
                category="molecule",
                insight_type="info",
                title="VRT-001",
                content=(
                    "Mechanism: Dual GLP-1/GIP receptor agonist administered via once-weekly "
                    "subcutaneous injection. Target: GLP-1R and GIPR co-activation. "
                    "Indication: Type 2 Diabetes Mellitus and obesity (BMI ≥30)."
                ),
                importance="high",
                extra_data={
                    "name": "VRT-001",
                    "mechanism": "Dual GLP-1/GIP receptor agonist",
                    "target": "GLP-1 receptor and GIP receptor",
                    "indication": "Type 2 Diabetes Mellitus; obesity (BMI ≥30)",
                    "phase": "Phase 2b",
                    "chemical_class": "Peptide analogue",
                    "route_of_administration": "Subcutaneous injection (once weekly)",
                    "key_findings": [
                        "1.8% mean HbA1c reduction vs 0.9% placebo at 26 weeks",
                        "12.4% mean body weight reduction at highest dose",
                        "Clean cardiovascular safety profile to date",
                    ],
                    "source": source,
                },
            ),
            # Clinical
            ProjectInsight(
                project_id=project.id,
                category="clinical",
                insight_type="highlight",
                title="Phase 2b Primary Endpoint Met with High Significance",
                content=(
                    "VRT-001 15 mg achieved a mean HbA1c reduction of 1.8% from baseline vs "
                    "0.9% for placebo at 26 weeks (p<0.001). All three dose cohorts (5 mg, "
                    "10 mg, 15 mg) demonstrated statistically significant HbA1c reductions, "
                    "establishing a clear dose-response relationship across 312 patients."
                ),
                importance="high",
                extra_data={
                    "source": source,
                    "page": 12,
                    "trial_phase": "Phase 2b",
                    "endpoint": "Primary — HbA1c reduction at 26 weeks",
                    "result": "−1.8% (15 mg) vs −0.9% (placebo), p<0.001",
                    "statistical_significance": "p<0.001",
                    "patient_population": "312 patients, T2DM, HbA1c 7.5–10.5%",
                },
            ),
            ProjectInsight(
                project_id=project.id,
                category="clinical",
                insight_type="highlight",
                title="Best-in-Class Weight Reduction at 15 mg Dose",
                content=(
                    "Patients on VRT-001 15 mg lost a mean 12.4% body weight over 26 weeks, "
                    "exceeding tirzepatide's Phase 2 comparator data (9.1%) at an equivalent "
                    "timepoint. Weight loss was sustained through the 52-week open-label "
                    "extension in the 89% of patients who continued."
                ),
                importance="high",
                extra_data={
                    "source": source,
                    "page": 18,
                    "trial_phase": "Phase 2b",
                    "endpoint": "Secondary — % body weight change at 26 weeks",
                    "result": "−12.4% (15 mg) vs −2.1% (placebo)",
                },
            ),
            ProjectInsight(
                project_id=project.id,
                category="clinical",
                insight_type="highlight",
                title="Favourable GI Tolerability vs Class Comparators",
                content=(
                    "Nausea incidence was 18% for VRT-001 15 mg vs 24–32% reported for "
                    "semaglutide and tirzepatide at comparable doses. Discontinuation due to "
                    "GI adverse events was 4.2%, below the 6–8% class benchmark. No serious "
                    "adverse events were attributed to study drug."
                ),
                importance="medium",
                extra_data={
                    "source": source,
                    "page": 27,
                    "patient_population": "Safety population, n=308",
                },
            ),
            # Regulatory
            ProjectInsight(
                project_id=project.id,
                category="regulatory",
                insight_type="finding",
                title="FDA Fast Track Designation Granted — T2DM Indication",
                content=(
                    "FDA granted Fast Track Designation for VRT-001 in Type 2 Diabetes in "
                    "March 2025, enabling rolling NDA submission and more frequent FDA "
                    "interactions. A Pre-NDA meeting is scheduled for Q2 2026 ahead of planned "
                    "Phase 3 initiation."
                ),
                importance="high",
                extra_data={
                    "source": source,
                    "page": 41,
                    "evidence": "FDA letter dated 2025-03-18, reference #2025-FTD-00412",
                },
            ),
            ProjectInsight(
                project_id=project.id,
                category="regulatory",
                insight_type="finding",
                title="No Prior Clinical Holds or Safety Flags on IND",
                content=(
                    "IND #148-332 has been active since 2022 with no clinical holds issued. "
                    "The Phase 1 safety package was accepted without modification. The "
                    "DSMB reviewed unblinded interim data at Week 13 and recommended "
                    "continuation without protocol amendment."
                ),
                importance="medium",
                extra_data={"source": source, "page": 39},
            ),
            # Manufacturing
            ProjectInsight(
                project_id=project.id,
                category="manufacturing",
                insight_type="finding",
                title="GMP Drug Substance Manufactured at Qualified CMO",
                content=(
                    "Drug substance (peptide API) is manufactured under GMP at Lonza AG "
                    "(Visp, Switzerland), with a secondary supplier qualification in progress "
                    "at PolyPeptide Group. Current batch yield is 68% with a target of 75% "
                    "for commercial scale. Formulated drug product is filled at Catalent "
                    "Biologics (Bloomington, IN)."
                ),
                importance="medium",
                extra_data={"source": source, "page": 55},
            ),
            ProjectInsight(
                project_id=project.id,
                category="manufacturing",
                insight_type="finding",
                title="24-Month Stability Data Supports Room-Temperature Storage",
                content=(
                    "Accelerated and real-time stability studies confirm 24-month shelf life "
                    "at 25°C/60% RH — a commercial differentiator vs refrigerated competitors. "
                    "A single-use autoinjector device has completed human factors studies with "
                    "96% successful injection rate."
                ),
                importance="high",
                extra_data={"source": source, "page": 58},
            ),
            # IP
            ProjectInsight(
                project_id=project.id,
                category="ip",
                insight_type="finding",
                title="Core Composition Patent Expires 2043 (US/EU)",
                content=(
                    "US Patent 11,234,891 and EP3,821,456 cover the VRT-001 peptide sequence "
                    "and formulation, expiring in 2043. Three additional method-of-use patents "
                    "covering the obesity indication are pending (expected grant Q3 2026). No "
                    "freedom-to-operate issues identified in FTO analysis completed July 2025."
                ),
                importance="high",
                extra_data={"source": source, "page": 62},
            ),
            ProjectInsight(
                project_id=project.id,
                category="ip",
                insight_type="finding",
                title="Orphan Drug Designation Pending for Rare Metabolic Subpopulation",
                content=(
                    "An ODD application was filed in August 2025 for use in POMC-deficiency "
                    "obesity, a rare genetic form affecting ~8,000 US patients. If granted, "
                    "this provides 7-year US market exclusivity in that subindication independent "
                    "of the primary patent estate."
                ),
                importance="medium",
                extra_data={"source": source, "page": 65},
            ),
            # Commercial
            ProjectInsight(
                project_id=project.id,
                category="commercial",
                insight_type="finding",
                title="Addressable Market >$40B by 2030 in GLP-1 Class",
                content=(
                    "The GLP-1/GIP agonist market is projected to reach $42B by 2030 (IQVIA, "
                    "2024). VRT-001's room-temperature stability and superior weight-loss "
                    "profile position it for premium pricing ($18,000–22,000/year list price "
                    "modelled). Peak sales estimate of $3.2B annually by Year 6 post-launch."
                ),
                importance="high",
                extra_data={"source": source, "page": 71},
            ),
            ProjectInsight(
                project_id=project.id,
                category="commercial",
                insight_type="finding",
                title="Payer Landscape Favourable for Differentiated Profile",
                content=(
                    "Express Scripts and CVS Caremark have indicated willingness to include "
                    "room-temperature GLP-1 agents on formulary at Tier 2 with step-edit to "
                    "existing agents. Weight-loss reimbursement expanding: 12 states now mandate "
                    "obesity drug coverage, up from 4 in 2023."
                ),
                importance="medium",
                extra_data={"source": source, "page": 74},
            ),
            # Strategic
            ProjectInsight(
                project_id=project.id,
                category="strategic",
                insight_type="highlight",
                title="Room-Temperature Formulation is Primary Differentiator",
                content=(
                    "The only GLP-1/GIP agonist with confirmed 24-month room-temperature "
                    "stability. This eliminates cold-chain requirements, reduces pharmacy "
                    "handling costs by ~$400/patient/year, and opens distribution in markets "
                    "with limited cold-chain infrastructure (Southeast Asia, LatAm)."
                ),
                importance="high",
                extra_data={"source": source, "page": 6},
            ),
            ProjectInsight(
                project_id=project.id,
                category="strategic",
                insight_type="highlight",
                title="Cardiovascular Outcomes Trial Needed Before MACE Label Claim",
                content=(
                    "No CVOT has been initiated. FDA is unlikely to grant a cardiovascular risk "
                    "reduction label claim without one. A 3,500-patient CVOT would take ~4 years "
                    "and cost ~$180M. Competitors Novo Nordisk and Lilly already have approved "
                    "CVOT claims — this is a medium-term strategic gap to close post-approval."
                ),
                importance="medium",
                extra_data={"source": source, "page": 8},
            ),
            # Risk
            ProjectInsight(
                project_id=project.id,
                category="risk",
                insight_type="risk",
                title="Phase 3 Size and Cost Risk",
                content=(
                    "Regulatory guidance requires a minimum 2,500-patient Phase 3 programme "
                    "with 52-week primary endpoint. Estimated cost is $280–340M and 36-month "
                    "timeline. Any enrolment slowdown or protocol amendment could delay NDA "
                    "submission by 12–18 months, shifting launch from 2029 to 2030–2031."
                ),
                importance="high",
                extra_data={
                    "source": source,
                    "page": 79,
                    "mitigation": "Pre-negotiate site agreements and activate 45 sites globally before IND amendment.",
                    "actionable_insight": "Request Phase 3 protocol draft and site activation plan before close.",
                },
            ),
            ProjectInsight(
                project_id=project.id,
                category="risk",
                insight_type="risk",
                title="Competitive Intensity: Tirzepatide and Semaglutide Have Entrenched Market Position",
                content=(
                    "Tirzepatide (Eli Lilly) and semaglutide (Novo Nordisk) collectively hold "
                    ">80% of the GLP-1 market. Both have CVOT approvals, established payer "
                    "formulary positions, and large sales forces. VRT-001 must demonstrate "
                    "clear head-to-head superiority — not just non-inferiority — to gain "
                    "meaningful market share."
                ),
                importance="high",
                extra_data={
                    "source": source,
                    "page": 80,
                    "mitigation": "Position room-temperature advantage + cost-of-goods story with payers.",
                },
            ),
            ProjectInsight(
                project_id=project.id,
                category="risk",
                insight_type="risk",
                title="Single CMO Dependency for Drug Substance",
                content=(
                    "100% of drug substance is currently sourced from Lonza Visp. Secondary "
                    "supplier qualification is in progress but will not complete until Q4 2026. "
                    "Any Lonza capacity issue or GMP failure before secondary qualification "
                    "would halt clinical supply for Phase 3."
                ),
                importance="medium",
                extra_data={
                    "source": source,
                    "page": 56,
                    "mitigation": "Accelerate PolyPeptide qualification; negotiate priority capacity reservation with Lonza.",
                },
            ),
            # Key findings
            ProjectInsight(
                project_id=project.id,
                category="key_finding",
                insight_type="finding",
                title="Primary Endpoint: HbA1c Reduction",
                content=(
                    "VRT-001 15 mg demonstrated a mean HbA1c reduction of 1.8% vs 0.9% "
                    "placebo at 26 weeks (p<0.001), with 73% of patients achieving HbA1c <7.0%."
                ),
                importance="high",
                extra_data={"source": source, "page": 12, "section_heading": "Primary Efficacy Results"},
            ),
            ProjectInsight(
                project_id=project.id,
                category="key_finding",
                insight_type="finding",
                title="Weight Loss Exceeds Class Benchmark",
                content=(
                    "Mean body weight reduction of 12.4% at 26 weeks on 15 mg dose. "
                    "63% of patients achieved ≥10% weight loss — a threshold associated with "
                    "meaningful cardiometabolic benefit."
                ),
                importance="high",
                extra_data={"source": source, "page": 18, "section_heading": "Secondary Efficacy Endpoints"},
            ),
            ProjectInsight(
                project_id=project.id,
                category="key_finding",
                insight_type="finding",
                title="Room-Temperature Stability Confirmed at 24 Months",
                content=(
                    "ICH Q1A-compliant stability studies confirm drug product remains within "
                    "specification at 25°C/60% RH for 24 months. This is a manufacturing "
                    "differentiator not yet achieved by any approved GLP-1 agonist."
                ),
                importance="high",
                extra_data={"source": source, "page": 58, "section_heading": "CMC / Stability Data"},
            ),
            ProjectInsight(
                project_id=project.id,
                category="key_finding",
                insight_type="finding",
                title="FDA Fast Track Granted; Pre-NDA Meeting Scheduled Q2 2026",
                content=(
                    "Fast Track Designation enables rolling NDA submission and monthly FDA "
                    "interactions. Management targets Phase 3 IND submission Q3 2026 and "
                    "NDA filing Q1 2029."
                ),
                importance="medium",
                extra_data={"source": source, "page": 41, "section_heading": "Regulatory Strategy"},
            ),
        ]

        for insight in insights:
            db.add(insight)

        db.commit()

    except Exception as e:
        db.rollback()
        import logging
        logging.getLogger(__name__).warning(f"Demo seed failed (non-fatal): {e}")
    finally:
        db.close()
