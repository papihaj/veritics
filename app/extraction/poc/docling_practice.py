import json
from pathlib import Path

from docling.document_converter import DocumentConverter

INPUT_PDF = Path("data/sample_docs/209637Orig1s000ClinPharmR.pdf")
OUTPUT_DIR = Path("data/outputs/docling")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

converter = DocumentConverter()

result = converter.convert(str(INPUT_PDF))

# Save Markdown
md_path = OUTPUT_DIR / "ozempic_clin_pharm.md"
md_path.write_text(result.document.export_to_markdown(), encoding="utf-8")

# Save JSON
json_path = OUTPUT_DIR / "ozempic_clin_pharm.json"
json_path.write_text(json.dumps(result.document.export_to_dict(), indent=2), encoding="utf-8")

print("Docling conversion complete")
print(f"Markdown: {md_path}")
print(f"JSON: {json_path}")
