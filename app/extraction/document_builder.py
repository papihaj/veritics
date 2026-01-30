from datetime import datetime
from typing import List, Dict, Optional, Any

from app.extraction.schema_models import Document, DocumentMetadata, Section, Table, Image, ContentBlock

class DocumentBuilder:
    def __init__(self, docling_output: Dict[str, Any]):
        self.raw = docling_output
        self.tables: Dict[str, Table] = {}
        self.images: Dict[str, Image] = {}
        self.sections: List[Section] = []
        self.section_stack: List[Section] = []
        self.block_counter = 0
        self._texts_cache = {text['self_ref']: text for text in self.raw.get('texts', [])}
        self._groups_cache = {group['self_ref']: group for group in self.raw.get('groups', [])}
        self._tables_cache = {table['self_ref']: table for table in self.raw.get('tables', [])}
        self._pictures_cache = {pic['self_ref']: pic for pic in self.raw.get('pictures', [])}


    def _resolve_ref(self, ref: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """Resolve a $ref pointer to actual content."""
        ref_path = ref.get('$ref', '')
        if ref_path.startswith('#/texts/'):
            return self._texts_cache.get(ref_path)
        elif ref_path.startswith('#/groups/'):
            return self._groups_cache.get(ref_path)
        elif ref_path.startswith('#/tables/'):
            return self._tables_cache.get(ref_path)
        elif ref_path.startswith('#/pictures/'):
            return self._pictures_cache.get(ref_path)
        return None


    def _get_page_from_prov(self, prov: List[Dict[str, Any]]) -> int:
        """Extract page number from provenance data."""
        if prov and len(prov) > 0:
            return prov[0].get('page_no', 1)
        return 1


    def build_metadata(self) -> DocumentMetadata:
        return DocumentMetadata(
            title=self.raw.get("name"),
            authors=[],
            source=self.raw.get("origin", {}).get("filename"),
            page_count=len(self.raw.get("pages", [])),
            created_at=datetime.utcnow().isoformat(),
        )
    

    def _start_section(self, heading: str, level: int, page: int) -> Section:
        sec_id = f"sec_{len(self.sections)}_{level}"
        section = Section(id=sec_id, heading=heading, level=level, pages=[page])

        # Pop sections with same or higher level
        while self.section_stack and self.section_stack[-1].level >= level:
            self.section_stack.pop()

        # Add to parent or root
        if self.section_stack:
            self.section_stack[-1].children.append(section)
        else:
            self.sections.append(section)

        self.section_stack.append(section)
        return section
    

    def _current_section(self) -> Section:
        if not self.section_stack:
            # Fallback root section
            root = Section(id="sec_root", heading="ROOT", level=0)
            self.sections.append(root)
            self.section_stack.append(root)
        return self.section_stack[-1]
    

    def _add_text(self, text: str, page: int):
        if not text.strip():
            return
        self.block_counter += 1
        block = ContentBlock(
            type="text",
            text=text,
            page=page,
            order=self.block_counter,
        )
        section = self._current_section()
        section.content_blocks.append(block)
        if page not in section.pages:
            section.pages.append(page)
    

    def _add_table_ref(self, table_id: str, page: int):
        self.block_counter += 1
        block = ContentBlock(
            type="table_ref",
            table_id=table_id,
            page=page,
            order=self.block_counter,
            position="after_text",
        )
        self._current_section().content_blocks.append(block)
    

    def _register_table(self, table_data: Dict[str, Any]) -> str:
        table_id = f"table_{len(self.tables) + 1}"
        prov = table_data.get('prov', [])
        page = self._get_page_from_prov(prov)
        
        table = Table(
            id=table_id,
            page=page,
            caption=table_data.get("captions", [None])[0] if table_data.get("captions") else None,
            structure=table_data.get("data", {}),
            raw_markdown=None,
        )
        self.tables[table_id] = table
        return table_id
    

    def _register_image(self, image_data: Dict[str, Any]) -> str:
        image_id = f"img_{len(self.images) + 1}"
        prov = image_data.get('prov', [])
        page = self._get_page_from_prov(prov)
        
        image = Image(
            id=image_id,
            page=page,
            role=image_data.get("role"),
            caption=image_data.get("captions", [None])[0] if image_data.get("captions") else None,
        )
        self.images[image_id] = image
        return image_id
    

    def _process_element(self, element: Dict[str, Any]):
        """Process a single element (text, group, table, or picture)."""
        label = element.get('label', '')
        text_content = element.get('text', '')
        prov = element.get('prov', [])
        page = self._get_page_from_prov(prov)

        # Detect heading levels based on label
        if 'header' in label.lower() or 'title' in label.lower():
            level = 1 if 'title' in label.lower() else 2
            self._start_section(heading=text_content, level=level, page=page)
        elif 'section' in label.lower():
            level = int(label.split('_')[-1]) if '_' in label else 2
            self._start_section(heading=text_content, level=level, page=page)
        else:
            # Regular text block
            self._add_text(text_content, page)
    

    def build(self) -> Document:
        metadata = self.build_metadata()

        # Process body content - it contains ordered references
        body = self.raw.get('body', {})
        for child_ref in body.get('children', []):
            element = self._resolve_ref(child_ref)
            if not element:
                continue

            if 'groups' in element.get('self_ref', ''):
                # Group contains children - process recursively
                for grandchild_ref in element.get('children', []):
                    grandchild = self._resolve_ref(grandchild_ref)
                    if grandchild:
                        self._process_element(grandchild)
            
            elif 'tables' in element.get('self_ref', ''):
                # Register and reference the table
                table_id = self._register_table(element)
                page = self._get_page_from_prov(element.get('prov', []))
                self._add_table_ref(table_id, page)
            
            elif 'pictures' in element.get('self_ref', ''):
                # Register image
                self._register_image(element)
            
            else:
                # Text element
                self._process_element(element)

        return Document(
            metadata=metadata,
            sections=self.sections,
            tables=self.tables,
            images=self.images,
        )