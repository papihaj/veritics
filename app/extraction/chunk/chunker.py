import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter


@dataclass
class Chunk:
    """Represents a single chunk with metadata."""

    id: str
    section_id: str
    section_heading: str
    section_level: int
    content: str
    start_page: int
    end_page: int
    chunk_index: int
    total_chunks: int
    token_count: int
    chunk_type: str = "text"  # "text" or "table"
    table_id: str = None
    is_key_finding: bool = False


class DocumentChunker:
    """Chunks pharmaceutical documents while preserving section hierarchy."""

    def __init__(
        self, chunk_size: int = 800, chunk_overlap: int = 80, encoding_name: str = "cl100k_base"
    ):
        """
        Args:
            chunk_size: Target chunk size in tokens
            chunk_overlap: Overlap between chunks in tokens
            encoding_name: Tiktoken encoding name
        """
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        self.encoding = tiktoken.get_encoding(encoding_name)

        # Character estimates (rough: 4 chars per token)
        self.char_size = chunk_size * 4
        self.char_overlap = chunk_overlap * 4

        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.char_size,
            chunk_overlap=self.char_overlap,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def count_tokens(self, text: str) -> int:
        """Count tokens in text."""
        return len(self.encoding.encode(text))

    def _format_table(self, table: dict) -> str:
        """Format table data into readable text."""
        if not table:
            return ""

        cells = table.get("structure", {}).get("table_cells", [])
        if not cells:
            return ""

        # Sort cells by row and column
        sorted_cells = sorted(
            cells,
            key=lambda x: (x.get("start_row_offset_idx", 0), x.get("start_col_offset_idx", 0)),
        )

        table_text = f"\n[TABLE: {table.get('id', 'unknown')}]\n"
        for cell in sorted_cells:
            cell_text = cell.get("text", "").strip()
            if cell_text:
                table_text += f"{cell_text} | "

        return table_text

    def extract_key_findings(self, sections: list) -> list:
        """Extract key findings from document sections.

        Uses phrase-level matching to avoid false positives from broad keywords
        matching TOC entries or boilerplate headers. Also requires a minimum
        amount of substantive content in the section.
        """
        key_findings = []

        # Phrase-level patterns that indicate substantive findings sections
        key_phrases = [
            "executive summary",
            "summary of",
            "conclusions",
            "recommendation",
            "key findings",
            "key results",
            "principal findings",
            "study results",
            "efficacy results",
            "safety results",
            "safety summary",
            "efficacy summary",
            "clinical summary",
            "benefit-risk",
            "overall conclusion",
            "important safety",
            "primary endpoint",
            "secondary endpoint",
        ]

        # Headings to explicitly skip (TOC, boilerplate, metadata)
        skip_patterns = [
            "table of contents",
            "life cycle",
            "risk assessment:",
            "list of",
            "glossary",
            "abbreviations",
            "references",
            "appendix",
            "signature",
            "attachment",
            "data sheet",
            "review data",
            "reviewer",
            "quality review",
            "quality assessment",
            "microbiological attributes",
        ]

        # Minimum token count for a section to be considered a real finding
        min_content_tokens = 50

        for section in sections:
            heading = section.get("heading", "").lower()

            # Skip TOC / boilerplate headings
            if any(skip in heading for skip in skip_patterns):
                continue

            # Check if section matches a key finding phrase
            if not any(phrase in heading for phrase in key_phrases):
                continue

            if section.get("content_blocks"):
                text_blocks = [
                    block.get("text", "")
                    for block in section["content_blocks"]
                    if block.get("type") == "text"
                ]
                combined = " ".join(text_blocks).strip()

                # Require minimum substantive content
                if combined and self.count_tokens(combined) >= min_content_tokens:
                    key_findings.append(
                        {
                            "section_id": section.get("id"),
                            "section_heading": section.get("heading"),
                            "content": combined,
                        }
                    )

        return key_findings

    def chunk_section(self, section: dict, section_index: int, tables_dict: dict = None) -> list:
        """Chunk a single section while keeping it intact (text only, no tables)."""
        chunks = []
        chunk_counter = 0
        tables_dict = tables_dict or {}

        # Extract ONLY text from content blocks (skip table_ref)
        text_blocks = []
        pages = set()

        for block in section.get("content_blocks", []):
            if block.get("type") == "text":
                text_blocks.append(block.get("text", ""))
                if block.get("page"):
                    pages.add(block["page"])

        section_text = " ".join(text_blocks)

        # Skip empty sections
        if not section_text.strip():
            return chunks

        # Prepend section heading so each chunk carries its context
        heading = section.get("heading", "")
        heading_prefix = f"[{heading}] " if heading else ""

        # Split section into chunks
        text_chunks = self.splitter.split_text(section_text)
        total_chunks = len(text_chunks)

        pages_list = sorted(pages) if pages else [1]
        start_page = pages_list[0] if pages_list else 1
        end_page = pages_list[-1] if pages_list else 1

        for chunk_idx, chunk_text in enumerate(text_chunks):
            prefixed_text = heading_prefix + chunk_text
            token_count = self.count_tokens(prefixed_text)

            chunk = Chunk(
                id=f"chunk_{section_index}_{chunk_counter}",
                section_id=section.get("id", ""),
                section_heading=section.get("heading", ""),
                section_level=section.get("level", 0),
                content=prefixed_text,
                start_page=start_page,
                end_page=end_page,
                chunk_index=chunk_idx,
                total_chunks=total_chunks,
                token_count=token_count,
                chunk_type="text",
                table_id=None,
                is_key_finding=False,
            )
            chunks.append(chunk)
            chunk_counter += 1

        return chunks

    def chunk_document(self, document: dict) -> dict:
        """
        Chunk entire document preserving section hierarchy.
        Keeps text and table chunks separate.

        Args:
            document: Structured document from docling

        Returns:
            Dict with chunks and metadata
        """
        all_chunks = []
        section_counter = 0

        sections = document.get("sections", [])
        tables_dict = document.get("tables", {})

        # Extract key findings
        key_findings = self.extract_key_findings(sections)

        # Process each section for text chunks
        for section in sections:
            section_chunks = self.chunk_section(section, section_counter, tables_dict)
            all_chunks.extend(section_chunks)
            section_counter += 1

        # Process tables as separate chunks (skip metadata/reviewer/TOC tables)
        table_counter = 0
        _table_skip_keywords = [
            "discipline", "reviewer", "division/office", "regulatory business",
            "supervisor", "team leader",
        ]
        import re
        _toc_pattern = re.compile(r"\.{4,}\s*\d+")  # "Executive Summary..............4"
        for table_id, table_data in tables_dict.items():
            table_content = self._format_table(table_data)
            token_count = self.count_tokens(table_content)

            # Skip tables that are just reviewer/signature metadata
            lower_content = table_content.lower()
            if any(kw in lower_content for kw in _table_skip_keywords):
                continue

            # Skip tables that are tables of contents (dotted leaders + page numbers)
            toc_matches = len(_toc_pattern.findall(table_content))
            if toc_matches >= 2:
                continue

            table_chunk = Chunk(
                id=f"chunk_table_{table_counter}",
                section_id="",
                section_heading=f"Table: {table_id}",
                section_level=0,
                content=table_content,
                start_page=table_data.get("page", 1),
                end_page=table_data.get("page", 1),
                chunk_index=0,
                total_chunks=1,
                token_count=token_count,
                chunk_type="table",
                table_id=table_id,
                is_key_finding=False,
            )
            all_chunks.append(table_chunk)
            table_counter += 1

        # Mark key findings - O(n) instead of O(n*m)
        key_finding_section_ids = {f["section_id"] for f in key_findings}
        key_finding_ids = set()
        for chunk in all_chunks:
            if chunk.section_id in key_finding_section_ids:
                chunk.is_key_finding = True
                key_finding_ids.add(chunk.id)

        return {
            "metadata": {
                "source": document.get("metadata", {}).get("source", "unknown"),
                "title": document.get("metadata", {}).get("title", ""),
                "original_page_count": document.get("metadata", {}).get("page_count", 0),
                "chunked_at": datetime.utcnow().isoformat(),
                "chunk_config": {
                    "target_chunk_size": self.chunk_size,
                    "chunk_overlap": self.chunk_overlap,
                    "encoding": "cl100k_base",
                },
            },
            "summary": {
                "total_chunks": len(all_chunks),
                "text_chunks": sum(1 for c in all_chunks if c.chunk_type == "text"),
                "table_chunks": sum(1 for c in all_chunks if c.chunk_type == "table"),
                "key_finding_chunks": len(key_finding_ids),
                "sections": len(sections),
                "tables": len(tables_dict),
                "total_tokens": sum(chunk.token_count for chunk in all_chunks),
            },
            "key_findings": key_findings,
            "chunks": [asdict(chunk) for chunk in all_chunks],
        }


def chunk_document_from_file(input_path: str, output_path: str) -> None:
    """Load document, chunk it, and save results."""
    # Load document
    with open(input_path) as f:
        document = json.load(f)

    # Chunk
    chunker = DocumentChunker(chunk_size=800, chunk_overlap=80)
    result = chunker.chunk_document(document)

    # Save
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        json.dump(result, f, indent=2)

    print(f"✓ Chunked document saved to {output_path}")
    print(f"  - Total chunks: {result['summary']['total_chunks']}")
    print(f"  - Key findings: {result['summary']['key_finding_chunks']}")
    print(f"  - Total tokens: {result['summary']['total_tokens']}")


if __name__ == "__main__":
    input_file = "data/outputs/docling/ozempic_structured.json"
    output_file = "data/outputs/chunk/ozempic_chunks.json"

    if os.path.exists(input_file):
        chunk_document_from_file(input_file, output_file)
    else:
        print(f"Error: {input_file} not found")
