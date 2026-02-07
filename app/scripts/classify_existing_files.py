"""
Script to classify existing documents that don't have categories.

Run this to retroactively classify documents that were uploaded before
the classification feature was added.

Usage:
    python -m app.scripts.classify_existing_files
"""

import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.db.schema import ProjectFile, SessionLocal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def classify_existing_files():
    """Classify all files that don't have categories set."""
    db = SessionLocal()
    try:
        # Get files without categories (completed status only)
        files = (
            db.query(ProjectFile)
            .filter(
                ProjectFile.status == "completed",
            )
            .all()
        )

        files_to_classify = [f for f in files if not f.categories or f.categories == []]

        if not files_to_classify:
            logger.info("No files need classification.")
            return

        logger.info(f"Found {len(files_to_classify)} files to classify")

        for pf in files_to_classify:
            logger.info(f"Classifying: {pf.filename}")

            # For now, just set a default based on filename heuristics
            # A full classification would require re-downloading and parsing the document
            categories = classify_by_filename(pf.filename)

            pf.categories = categories
            logger.info(f"  -> {categories}")

        db.commit()
        logger.info("Classification complete.")

    except Exception as e:
        logger.error(f"Classification failed: {e}")
        db.rollback()
        raise

    finally:
        db.close()


def classify_by_filename(filename: str) -> list:
    """Simple heuristic classification based on filename."""
    filename_lower = filename.lower()
    categories = []

    # Clinical keywords
    if any(kw in filename_lower for kw in ["clinical", "trial", "study", "phase", "efficacy", "safety", "patient"]):
        categories.append("Clinical")

    # Regulatory keywords
    if any(kw in filename_lower for kw in ["fda", "ema", "regulatory", "approval", "ind", "nda", "bla", "submission"]):
        categories.append("Regulatory")

    # Manufacturing keywords
    if any(kw in filename_lower for kw in ["cmc", "manufacturing", "formulation", "stability", "batch", "production"]):
        categories.append("Manufacturing")

    # IP keywords
    if any(kw in filename_lower for kw in ["patent", "ip", "intellectual", "license", "exclusivity"]):
        categories.append("IP")

    # Commercial keywords
    if any(kw in filename_lower for kw in ["market", "commercial", "pricing", "competitor", "sales", "revenue"]):
        categories.append("Commercial")

    # Default to Regulatory if "FDA" is in the name but nothing else matched
    if not categories and "fda" in filename_lower:
        categories.append("Regulatory")

    # Default to Other if no matches
    if not categories:
        categories.append("Other")

    return categories


if __name__ == "__main__":
    classify_existing_files()
