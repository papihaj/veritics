"""NCBI E-Utilities and ClinicalTrials.gov API client."""

import json
import logging
import subprocess
from datetime import date
from urllib.parse import urlencode
from xml.etree import ElementTree

import httpx

logger = logging.getLogger(__name__)

EUTILS_BASE = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
CTGOV_BASE = "https://clinicaltrials.gov/api/v2/studies"

_TIMEOUT = 15.0



async def search_pubmed(
    query: str, max_results: int = 10, max_date: date | None = None
) -> list[str]:
    """Search PubMed and return a list of PMIDs.

    Args:
        max_date: If provided, only return articles published on or before this date.
    """
    params = {
        "db": "pubmed",
        "term": query,
        "retmax": max_results,
        "retmode": "json",
        "sort": "relevance",
    }
    if max_date:
        params["datetype"] = "pdat"
        params["maxdate"] = max_date.strftime("%Y/%m/%d")
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(f"{EUTILS_BASE}/esearch.fcgi", params=params)
            resp.raise_for_status()
            data = resp.json()
            return data.get("esearchresult", {}).get("idlist", [])
    except Exception:
        logger.exception("PubMed search failed for query: %s", query)
        return []


async def fetch_article_details(
    pmids: list[str], max_date: date | None = None
) -> list[dict]:
    """Fetch article metadata from PubMed for a list of PMIDs.

    Args:
        max_date: If provided, exclude articles published after this date (safety net).
    """
    if not pmids:
        return []

    params = {
        "db": "pubmed",
        "id": ",".join(pmids),
        "retmode": "xml",
    }
    try:
        async with httpx.AsyncClient(timeout=_TIMEOUT) as client:
            resp = await client.get(f"{EUTILS_BASE}/efetch.fcgi", params=params)
            resp.raise_for_status()
            articles = _parse_pubmed_xml(resp.text)

            if max_date:
                max_year = max_date.year
                articles = [
                    a for a in articles
                    if not a.get("year") or int(a["year"]) <= max_year
                ]

            return articles
    except Exception:
        logger.exception("PubMed fetch failed for PMIDs: %s", pmids)
        return []


def _parse_pubmed_xml(xml_text: str) -> list[dict]:
    """Parse PubMed efetch XML into clean dicts."""
    articles = []
    try:
        root = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return []

    for article_el in root.findall(".//PubmedArticle"):
        medline = article_el.find("MedlineCitation")
        if medline is None:
            continue

        pmid_el = medline.find("PMID")
        pmid = pmid_el.text if pmid_el is not None else ""

        art = medline.find("Article")
        if art is None:
            continue

        title_el = art.find("ArticleTitle")
        title = title_el.text if title_el is not None else ""

        # Authors
        authors = []
        author_list = art.find("AuthorList")
        if author_list is not None:
            for author in author_list.findall("Author"):
                last = author.findtext("LastName", "")
                fore = author.findtext("ForeName", "")
                if last:
                    authors.append(f"{last} {fore}".strip())

        # Journal
        journal_el = art.find("Journal")
        journal = ""
        year = ""
        if journal_el is not None:
            journal = journal_el.findtext("Title", "")
            ji = journal_el.find("JournalIssue")
            if ji is not None:
                pub_date = ji.find("PubDate")
                if pub_date is not None:
                    year = pub_date.findtext("Year", "")
                    if not year:
                        medline_date = pub_date.findtext("MedlineDate", "")
                        if medline_date:
                            year = medline_date[:4]

        # Abstract
        abstract_el = art.find("Abstract")
        abstract = ""
        if abstract_el is not None:
            parts = []
            for at in abstract_el.findall("AbstractText"):
                label = at.get("Label", "")
                text = "".join(at.itertext())
                if label:
                    parts.append(f"{label}: {text}")
                else:
                    parts.append(text)
            abstract = " ".join(parts)

        # MeSH terms
        mesh_terms = []
        mesh_list = medline.find("MeshHeadingList")
        if mesh_list is not None:
            for mh in mesh_list.findall("MeshHeading"):
                desc = mh.find("DescriptorName")
                if desc is not None and desc.text:
                    mesh_terms.append(desc.text)

        # DOI
        doi = ""
        article_ids = article_el.find("PubmedData/ArticleIdList")
        if article_ids is not None:
            for aid in article_ids.findall("ArticleId"):
                if aid.get("IdType") == "doi":
                    doi = aid.text or ""
                    break

        articles.append({
            "pmid": pmid,
            "title": title,
            "authors": authors[:5],  # Limit to first 5
            "journal": journal,
            "year": year,
            "abstract": abstract,
            "mesh_terms": mesh_terms[:10],
            "doi": doi,
        })

    return articles


async def search_clinical_trials(
    condition: str,
    intervention: str | None = None,
    max_results: int = 10,
    max_date: date | None = None,
) -> list[dict]:
    """Search ClinicalTrials.gov v2 API for related trials.

    Args:
        max_date: If provided, exclude trials that started after this date.
    """
    query_parts = [condition]
    if intervention:
        query_parts.append(intervention)

    params = {
        "query.cond": condition,
        "pageSize": max_results,
        "format": "json",
    }
    if intervention:
        params["query.intr"] = intervention

    # ClinicalTrials.gov blocks Python HTTP clients (TLS fingerprinting).
    # Use curl subprocess as a workaround.
    try:
        url = f"{CTGOV_BASE}?{urlencode(params)}"
        result = subprocess.run(
            ["curl", "-s", "--max-time", "15", url],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if result.returncode != 0:
            logger.warning("curl failed for ClinicalTrials.gov: %s", result.stderr)
            return []
        data = json.loads(result.stdout)
        trials = _parse_ctgov_studies(data)

        if max_date:
            filtered = []
            for trial in trials:
                start = trial.get("start_date")
                if not start:
                    filtered.append(trial)
                    continue
                try:
                    # start_date is YYYY-MM-DD or YYYY-MM or YYYY
                    start_year = int(str(start)[:4])
                    if start_year <= max_date.year:
                        filtered.append(trial)
                except (ValueError, TypeError):
                    filtered.append(trial)
            trials = filtered

        return trials
    except Exception:
        logger.exception("ClinicalTrials.gov search failed")
        return []


def _parse_ctgov_studies(data: dict) -> list[dict]:
    """Parse ClinicalTrials.gov v2 JSON response."""
    trials = []
    for study in data.get("studies", []):
        proto = study.get("protocolSection", {})
        ident = proto.get("identificationModule", {})
        status_mod = proto.get("statusModule", {})
        design = proto.get("designModule", {})
        sponsor_mod = proto.get("sponsorCollaboratorsModule", {})
        outcomes = proto.get("outcomesModule", {})

        nct_id = ident.get("nctId", "")
        title = ident.get("briefTitle", "")

        # Phase
        phases = design.get("phases", [])
        phase = ", ".join(phases) if phases else "N/A"

        # Status and start date
        status = status_mod.get("overallStatus", "")
        start_date_struct = status_mod.get("startDateStruct", {})
        start_date = start_date_struct.get("date", "")

        # Enrollment
        enrollment_info = design.get("enrollmentInfo", {})
        enrollment = enrollment_info.get("count")

        # Primary outcome
        primary_outcomes = outcomes.get("primaryOutcomes", [])
        primary_outcome = primary_outcomes[0].get("measure", "") if primary_outcomes else ""

        # Sponsor
        lead_sponsor = sponsor_mod.get("leadSponsor", {})
        sponsor = lead_sponsor.get("name", "")

        trials.append({
            "nct_id": nct_id,
            "title": title,
            "phase": phase,
            "status": status,
            "start_date": start_date,
            "enrollment": enrollment,
            "primary_outcome": primary_outcome,
            "sponsor": sponsor,
        })

    return trials
