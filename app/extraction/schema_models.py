from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any


@dataclass
class ContentBlock:
    type: str # 'text', 'table_ref', 'image_ref'
    page: int
    order: int
    text: Optional[str] = None
    table_id: Optional[str] = None
    image_id: Optional[str] = None
    position: Optional[str] = None # before_text | after_text


@dataclass
class Section:
    id: str
    heading: str
    level: int
    pages: List[int] = field(default_factory=list)
    content_blocks: List[ContentBlock] = field(default_factory=list)
    children: List["Section"] = field(default_factory=list)


@dataclass
class Table:
    id: str
    page: int
    caption: Optional[str]
    structure: Dict[str, Any]
    raw_markdown: Optional[str]
    source: str = "docling"


@dataclass
class Image:
    id: str
    page: int
    role: Optional[str] # diagram | table | figure
    caption: Optional[str]


@dataclass
class DocumentMetadata:
    title: Optional[str]
    authors: List[str]
    source: Optional[str]
    page_count: int
    created_at: str
    parser: str = "docling"


@dataclass
class Document:
    metadata: DocumentMetadata
    sections: List[Section]
    tables: Dict[str, Table]
    images: Dict[str, Image]