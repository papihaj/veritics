"""
Script to remove insights from files that don't have corresponding category tags.

This cleans up legacy insights that were created before the tagging feature
was properly enforced.

Usage:
    python -m app.scripts.cleanup_untagged_insights
"""

import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from app.db.schema import ProjectFile, ProjectInsight, SessionLocal

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


def cleanup_untagged_insights():
    """Remove insights from files that don't have corresponding tags or don't exist."""
    db = SessionLocal()

    try:
        # Get all projects with their files and categories
        files = db.query(ProjectFile).all()

        # Build maps for validation
        project_tags = {}  # project_id -> set of tagged categories
        project_filenames = {}  # project_id -> set of tagged filenames
        all_filenames = {}  # project_id -> set of all filenames (even untagged)

        for f in files:
            pid = f.project_id
            if pid not in project_tags:
                project_tags[pid] = set()
                project_filenames[pid] = set()
                all_filenames[pid] = set()

            all_filenames[pid].add(f.filename)

            if f.categories:
                project_filenames[pid].add(f.filename)
                for cat in f.categories:
                    # Map user tag to internal category
                    tag_to_category = {
                        "Clinical": "clinical",
                        "Regulatory": "regulatory",
                        "Manufacturing": "manufacturing",
                        "IP": "ip",
                        "Commercial": "commercial",
                    }
                    mapped = tag_to_category.get(cat)
                    if mapped:
                        project_tags[pid].add(mapped)

        logger.info(f"Found {len(project_tags)} projects with files")

        # Get all insights
        insights = db.query(ProjectInsight).all()
        logger.info(f"Found {len(insights)} total insights")

        to_delete = []

        for ins in insights:
            pid = ins.project_id
            source = (ins.extra_data or {}).get("source")
            category = ins.category

            # Check if source file exists at all
            if source and pid in all_filenames:
                if source not in all_filenames[pid]:
                    to_delete.append(ins)
                    logger.info(
                        f"  Marking {category} insight {ins.id} for deletion "
                        f"(source file '{source}' no longer exists)"
                    )
                    continue

            # For key_finding - check if source file is tagged
            if category == "key_finding":
                if pid in project_filenames and source:
                    if source not in project_filenames[pid]:
                        to_delete.append(ins)
                        logger.info(
                            f"  Marking key_finding {ins.id} for deletion "
                            f"(source '{source}' not tagged)"
                        )
                continue

            # For category insights (clinical, regulatory, etc.)
            if category in ("clinical", "regulatory", "manufacturing", "ip", "commercial", "risk", "strategic", "molecule"):
                if pid not in project_tags or category not in project_tags[pid]:
                    # Special case: risk, strategic, molecule don't map directly to tags
                    # They should be kept if the source file is tagged
                    if category in ("risk", "strategic", "molecule"):
                        if source and pid in project_filenames:
                            if source not in project_filenames[pid]:
                                to_delete.append(ins)
                                logger.info(
                                    f"  Marking {category} insight {ins.id} for deletion "
                                    f"(source '{source}' not tagged)"
                                )
                    else:
                        to_delete.append(ins)
                        logger.info(
                            f"  Marking {category} insight {ins.id} for deletion "
                            f"(no files tagged with this category)"
                        )

        if to_delete:
            logger.info(f"\nDeleting {len(to_delete)} orphaned/untagged insights...")
            for ins in to_delete:
                db.delete(ins)
            db.commit()
            logger.info("Cleanup complete.")
        else:
            logger.info("No orphaned insights found. Database is clean.")

    except Exception as e:
        logger.error(f"Cleanup failed: {e}")
        db.rollback()
        raise

    finally:
        db.close()


if __name__ == "__main__":
    cleanup_untagged_insights()
