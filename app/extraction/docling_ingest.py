import json
import sys
from pathlib import Path

from docling.document_converter import DocumentConverter

sys.path.insert(0, str(Path(__file__).parent))

from document_builder import DocumentBuilder

INPUT_PDF = Path("data/sample_docs/209637Orig1s000ClinPharmR.pdf")
OUTPUT_DIR = Path("data/outputs/docling")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

converter = DocumentConverter()

result = converter.convert(str(INPUT_PDF))

# Convert to schema
builder = DocumentBuilder(result.document.export_to_dict())
structured_doc = builder.build()

# Save structured document as JSON
json_path = OUTPUT_DIR / "ozempic_structured.json"
json_path.write_text(
    json.dumps(
        {
            "metadata": {
                "title": structured_doc.metadata.title,
                "authors": structured_doc.metadata.authors,
                "source": structured_doc.metadata.source,
                "page_count": structured_doc.metadata.page_count,
                "created_at": structured_doc.metadata.created_at,
                "parser": structured_doc.metadata.parser,
            },
            "sections": [
                {
                    "id": s.id,
                    "heading": s.heading,
                    "level": s.level,
                    "pages": s.pages,
                    "content_blocks": [
                        {
                            "type": cb.type,
                            "page": cb.page,
                            "order": cb.order,
                            "text": cb.text,
                            "table_id": cb.table_id,
                            "image_id": cb.image_id,
                            "position": cb.position,
                        }
                        for cb in s.content_blocks
                    ],
                    "children": [],  # Simplified for now
                }
                for s in structured_doc.sections
            ],
            "tables": {
                tid: {
                    "id": t.id,
                    "page": t.page,
                    "caption": t.caption,
                    "structure": t.structure,
                    "raw_markdown": t.raw_markdown,
                    "source": t.source,
                }
                for tid, t in structured_doc.tables.items()
            },
            "images": {
                iid: {
                    "id": i.id,
                    "page": i.page,
                    "role": i.role,
                    "caption": i.caption,
                }
                for iid, i in structured_doc.images.items()
            },
        },
        indent=2,
    ),
    encoding="utf-8",
)

print("Docling conversion and structuring complete")
print(f"Structured JSON: {json_path}")
