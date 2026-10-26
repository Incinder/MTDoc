from pathlib import Path
from typing import Any

import markdown
from bs4 import BeautifulSoup
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from ..config import settings
from .base import BaseConverter, ConversionResult, ConverterRegistry


class DOCXConverter(BaseConverter):
    """Convert Markdown to DOCX using python-docx."""
    
    @property
    def name(self) -> str:
        return "docx"
    
    @property
    def output_extension(self) -> str:
        return ".docx"
    
    @property
    def supported_input_extensions(self) -> list[str]:
        return [".md", ".markdown", ".txt"]
    
    def _markdown_to_html(self, md_content: str) -> str:
        """Convert Markdown to HTML."""
        md = markdown.Markdown(
            extensions=[
                "extra",
                "codehilite",
                "toc",
                "tables",
                "fenced_code",
                "attr_list",
                "def_list",
                "footnotes",
                "md_in_html",
            ],
            extension_configs={
                "codehilite": {"css_class": "highlight", "use_pygments": True},
            }
        )
        return md.convert(md_content)
    
    def _process_html(self, html: str, doc: Any) -> None:
        """Process HTML and add to DOCX document."""
        soup = BeautifulSoup(html, "html.parser")
        
        for element in soup.children:
            if getattr(element, "name", None) is None:
                text = str(element).strip()
                if text:
                    self._add_paragraph(doc, text)
            else:
                self._process_element(doc, element)
    
    def _process_element(self, doc: Any, element: Any) -> None:
        """Process a single HTML element."""
        name = element.name.lower()
        
        if name in ["h1", "h2", "h3", "h4", "h5", "h6"]:
            level = int(name[1])
            self._add_heading(doc, element.get_text(), level)
        
        elif name == "p":
            self._add_paragraph(doc, element.get_text())
        
        elif name in ["ul", "ol"]:
            self._add_list(doc, element, name == "ol")
        
        elif name == "blockquote":
            self._add_blockquote(doc, element)
        
        elif name == "pre":
            self._add_code_block(doc, element)
        
        elif name == "table":
            self._add_table(doc, element)
        
        elif name == "hr":
            self._add_horizontal_rule(doc)
        
        elif name == "div":
            for child in element.children:
                if child.name:
                    self._process_element(doc, child)
        
        else:
            text = element.get_text().strip()
            if text:
                self._add_paragraph(doc, text)
    
    def _add_heading(self, doc: Any, text: str, level: int) -> None:
        heading = doc.add_heading(text.strip(), level=min(level, 9))
        for run in heading.runs:
            run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
    
    def _add_paragraph(self, doc: Any, text: str, style: str | None = None) -> None:
        if not text.strip():
            return
        p = doc.add_paragraph(text.strip(), style=style)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.space_before = Pt(3)
    
    def _add_list(self, doc: Any, element: Any, ordered: bool) -> None:
        for i, li in enumerate(element.find_all("li", recursive=False), 1):
            text = li.get_text().strip()
            if text:
                if ordered:
                    p = doc.add_paragraph(f"{i}. {text}", style="List Number")
                else:
                    p = doc.add_paragraph(text, style="List Bullet")
                p.paragraph_format.space_after = Pt(3)
                
                nested_lists = li.find_all(["ul", "ol"], recursive=False)
                for nested in nested_lists:
                    self._add_list(doc, nested, nested.name == "ol")
    
    def _add_blockquote(self, doc: Any, element: Any) -> None:
        text = element.get_text().strip()
        if text:
            p = doc.add_paragraph(text, style="Quote")
            p.paragraph_format.left_indent = Cm(1.5)
            for run in p.runs:
                run.font.italic = True
                run.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    
    def _add_code_block(self, doc: Any, element: Any) -> None:
        code = element.find("code")
        text = code.get_text() if code else element.get_text()
        
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(6)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.left_indent = Cm(0.5)
        
        run = p.add_run(text)
        run.font.name = "Consolas"
        run.font.size = Pt(9)
        run.font.color.rgb = RGBColor(0xD4, 0xD4, 0xD4)
        
        shading = p._p.get_or_add_pPr().makeelement(
            qn("w:shd"), {
                qn("w:fill"): "1E1E1E",
                qn("w:val"): "clear"
            }
        )
        p._p.pPr.append(shading)
    
    def _add_table(self, doc: Any, element: Any) -> None:
        rows = element.find_all("tr")
        if not rows:
            return
        
        first_row = rows[0]
        headers = first_row.find_all(["th", "td"])
        cols = len(headers)
        
        table = doc.add_table(rows=1, cols=cols)
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        
        hdr_cells = table.rows[0].cells
        for i, th in enumerate(headers):
            hdr_cells[i].text = th.get_text().strip()
            for p in hdr_cells[i].paragraphs:
                for run in p.runs:
                    run.bold = True
        
        for tr in rows[1:]:
            cells = tr.find_all(["td", "th"])
            if len(cells) == cols:
                row_cells = table.add_row().cells
                for i, td in enumerate(cells):
                    row_cells[i].text = td.get_text().strip()
    
    def _add_horizontal_rule(self, doc: Any) -> None:
        p = doc.add_paragraph()
        p.paragraph_format.space_before = Pt(12)
        p.paragraph_format.space_after = Pt(12)
        pPr = p._p.get_or_add_pPr()
        pBdr = pPr.makeelement(qn("w:pBdr"), {})
        bottom = pBdr.makeelement(qn("w:bottom"), {
            qn("w:val"): "single",
            qn("w:sz"): "12",
            qn("w:space"): "1",
            qn("w:color"): "CCCCCC"
        })
        pBdr.append(bottom)
        pPr.append(pBdr)
    
    async def convert(
        self,
        input_path: Path,
        output_path: Path,
        **kwargs: Any,
    ) -> ConversionResult:
        try:
            md_content = input_path.read_text(encoding="utf-8")
            html = self._markdown_to_html(md_content)
            
            if self.config and self.config.template:
                doc = Document(self.config.template)
            else:
                doc = Document()
                
                style = doc.styles["Normal"]
                font = style.font
                font.name = "Calibri"
                font.size = Pt(11)
                style.paragraph_format.space_after = Pt(6)
            
            self._process_html(html, doc)
            doc.save(str(output_path))
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata={"paragraphs": len(doc.paragraphs), "tables": len(doc.tables)}
            )
        except Exception as e:  # noqa: BLE001 - converters must not crash, errors go to ConversionResult
            return ConversionResult(success=False, error=str(e))


def register(registry: ConverterRegistry) -> None:
    """Register the DOCX converter."""
    config = settings.docx if settings.docx.enabled else None
    registry.register(DOCXConverter(config))