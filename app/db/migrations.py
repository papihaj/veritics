"""
Simple migration script to add new columns to existing tables.
Run this once after pulling the latest schema changes.
"""
import sqlite3
from app.core.config import DB_PATH


def migrate():
    """Add missing columns to the projects table."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Check existing columns in projects table
    cursor.execute("PRAGMA table_info(projects)")
    existing_columns = {row[1] for row in cursor.fetchall()}

    # Add status column if not exists
    if "status" not in existing_columns:
        print("Adding 'status' column to projects table...")
        cursor.execute(
            "ALTER TABLE projects ADD COLUMN status VARCHAR(20) DEFAULT 'active'"
        )

    # Add team_members column if not exists
    if "team_members" not in existing_columns:
        print("Adding 'team_members' column to projects table...")
        cursor.execute("ALTER TABLE projects ADD COLUMN team_members JSON")

    conn.commit()
    conn.close()
    print("Migration complete!")


if __name__ == "__main__":
    migrate()
