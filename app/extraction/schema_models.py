from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ContentBlock:
    type: str  # 'text', 'table_ref', 'image_ref'
    page: int
    order: int
    text: str | None = None
    table_id: str | None = None
    image_id: str | None = None
    position: str | None = None  # before_text | after_text


@dataclass
class Section:
    id: str
    heading: str
    level: int
    pages: list[int] = field(default_factory=list)
    content_blocks: list[ContentBlock] = field(default_factory=list)
    children: list[Section] = field(default_factory=list)


@dataclass
class Table:
    id: str
    page: int
    caption: str | None
    structure: dict[str, Any]
    raw_markdown: str | None
    source: str = "docling"


@dataclass
class Image:
    id: str
    page: int
    role: str | None  # diagram | table | figure
    caption: str | None


@dataclass
class DocumentMetadata:
    title: str | None
    authors: list[str]
    source: str | None
    page_count: int
    created_at: str
    parser: str = "docling"


@dataclass
class Document:
    metadata: DocumentMetadata
    sections: list[Section]
    tables: dict[str, Table]
    images: dict[str, Image]
