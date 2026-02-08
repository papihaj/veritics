"""
Simple migration script to add new columns to existing tables.
Run this once after pulling the latest schema changes.
"""

import sqlite3

from app.core.config import DB_PATH


def migrate():
    """Add missing columns to the database tables."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # === Projects table migrations ===
    cursor.execute("PRAGMA table_info(projects)")
    existing_columns = {row[1] for row in cursor.fetchall()}

    # Add status column if not exists
    if "status" not in existing_columns:
        print("Adding 'status' column to projects table...")
        cursor.execute("ALTER TABLE projects ADD COLUMN status VARCHAR(20) DEFAULT 'active'")

    # Add team_members column if not exists
    if "team_members" not in existing_columns:
        print("Adding 'team_members' column to projects table...")
        cursor.execute("ALTER TABLE projects ADD COLUMN team_members JSON")

    # === Project files table migrations ===
    cursor.execute("PRAGMA table_info(project_files)")
    pf_columns = {row[1] for row in cursor.fetchall()}

    if "categories" not in pf_columns:
        print("Adding 'categories' column to project_files table...")
        cursor.execute("ALTER TABLE project_files ADD COLUMN categories JSON")

    # === Documents table migrations ===
    cursor.execute("PRAGMA table_info(documents)")
    doc_columns = {row[1] for row in cursor.fetchall()}

    if "document_date" not in doc_columns:
        print("Adding 'document_date' column to documents table...")
        cursor.execute("ALTER TABLE documents ADD COLUMN document_date DATETIME")

    # === Chunks table migrations ===
    cursor.execute("PRAGMA table_info(chunks)")
    chunks_columns = {row[1] for row in cursor.fetchall()}

    # Add project_id column if not exists
    if "project_id" not in chunks_columns:
        print("Adding 'project_id' column to chunks table...")
        cursor.execute("ALTER TABLE chunks ADD COLUMN project_id INTEGER REFERENCES projects(id)")

    # Add is_key_finding column if not exists
    if "is_key_finding" not in chunks_columns:
        print("Adding 'is_key_finding' column to chunks table...")
        cursor.execute("ALTER TABLE chunks ADD COLUMN is_key_finding BOOLEAN DEFAULT 0")

    # Add chroma_id column if not exists
    if "chroma_id" not in chunks_columns:
        print("Adding 'chroma_id' column to chunks table...")
        cursor.execute("ALTER TABLE chunks ADD COLUMN chroma_id VARCHAR(255)")

    # Add embedding_model column if not exists
    if "embedding_model" not in chunks_columns:
        print("Adding 'embedding_model' column to chunks table...")
        cursor.execute("ALTER TABLE chunks ADD COLUMN embedding_model VARCHAR(100)")

    # Add created_at column if not exists
    if "created_at" not in chunks_columns:
        print("Adding 'created_at' column to chunks table...")
        cursor.execute(
            "ALTER TABLE chunks ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP"
        )

    conn.commit()
    conn.close()
    print("Migration complete!")


if __name__ == "__main__":
    migrate()
