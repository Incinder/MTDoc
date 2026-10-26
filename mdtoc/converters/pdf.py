from pathlib import Path
from typing import Any

import markdown
from weasyprint import CSS, HTML
from weasyprint.text.fonts import FontConfiguration

from ..config import settings
from .base import BaseConverter, ConversionResult, ConverterRegistry


class PDFConverter(BaseConverter):
    """Convert Markdown to PDF using WeasyPrint."""
    
    @property
    def name(self) -> str:
        return "pdf"
    
    @property
    def output_extension(self) -> str:
        return ".pdf"
    
    @property
    def supported_input_extensions(self) -> list[str]:
        return [".md", ".markdown", ".txt"]
    
    def _get_doc_title(self, md: markdown.Markdown, default: str = "Document") -> str:
        meta = getattr(md, "Meta", None) or {}
        titles = meta.get("title") or [default]
        return str(titles[0])

    def _markdown_to_html(self, md_content: str) -> str:
        """Convert Markdown to HTML with extensions."""
        md = markdown.Markdown(
            extensions=[
                "extra",
                "meta",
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
                "toc": {"permalink": True},
            }
        )
        html = md.convert(md_content)
        title = self._get_doc_title(md)
        return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{title}</title>
    <style>
        {self._get_default_css()}
        {self.config.css if self.config and self.config.css else ''}
    </style>
</head>
<body>
    <div class="container">
        {html}
    </div>
</body>
</html>
"""
    
    def _get_default_css(self) -> str:
        """Get default CSS for PDF output."""
        page_size = self.config.page_size if self.config else "A4"
        margins = {
            "top": self.config.margin_top if self.config else "2cm",
            "bottom": self.config.margin_bottom if self.config else "2cm",
            "left": self.config.margin_left if self.config else "2cm",
            "right": self.config.margin_right if self.config else "2cm",
        }
        
        return f"""
@page {{
    size: {page_size};
    margin: {margins['top']} {margins['right']} {margins['bottom']} {margins['left']};
    @bottom-center {{
        content: counter(page);
        font-size: 10pt;
        color: #666;
    }}
}}

body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
    line-height: 1.6;
    color: #333;
    max-width: 100%;
}}

.container {{
    padding: 0;
}}

h1, h2, h3, h4, h5, h6 {{
    color: #1a1a1a;
    margin-top: 1.5em;
    margin-bottom: 0.5em;
    line-height: 1.3;
    page-break-after: avoid;
}}

h1 {{ font-size: 2.5em; border-bottom: 2px solid #eee; padding-bottom: 0.3em; }}
h2 {{ font-size: 2em; border-bottom: 1px solid #eee; padding-bottom: 0.2em; }}
h3 {{ font-size: 1.5em; }}
h4 {{ font-size: 1.25em; }}
h5 {{ font-size: 1.1em; }}
h6 {{ font-size: 1em; }}

p {{ margin: 0.8em 0; }}

code {{
    font-family: 'SF Mono', 'Monaco', 'Inconsolata', 'Fira Mono', 'Droid Sans Mono', monospace;
    font-size: 0.9em;
    background: #f4f4f4;
    padding: 0.2em 0.4em;
    border-radius: 3px;
}}

pre {{
    background: #1e1e1e;
    color: #d4d4d4;
    padding: 1em;
    border-radius: 6px;
    overflow-x: auto;
    page-break-inside: avoid;
}}

pre code {{
    background: none;
    padding: 0;
    font-size: 0.85em;
    color: inherit;
}}

blockquote {{
    border-left: 4px solid #ddd;
    margin: 1em 0;
    padding-left: 1em;
    color: #666;
    font-style: italic;
}}

table {{
    border-collapse: collapse;
    width: 100%;
    margin: 1em 0;
    page-break-inside: avoid;
}}

th, td {{
    border: 1px solid #ddd;
    padding: 0.75em;
    text-align: left;
}}

th {{
    background: #f4f4f4;
    font-weight: 600;
}}

tr:nth-child(even) {{
    background: #fafafa;
}}

img {{
    max-width: 100%;
    height: auto;
    display: block;
    margin: 1em auto;
    page-break-inside: avoid;
}}

ul, ol {{
    margin: 0.8em 0;
    padding-left: 2em;
}}

li {{ margin: 0.3em 0; }}

hr {{
    border: none;
    border-top: 2px solid #eee;
    margin: 2em 0;
}}

a {{
    color: #0366d6;
    text-decoration: none;
}}

a:hover {{ text-decoration: underline; }}

.highlight {{
    background: #1e1e1e;
    border-radius: 6px;
    padding: 1em;
    overflow-x: auto;
}}

.toc {{
    background: #f8f8f8;
    border: 1px solid #ddd;
    border-radius: 6px;
    padding: 1.5em;
    margin: 1.5em 0;
}}

.toc ul {{ list-style: none; padding-left: 1.5em; }}
.toc a {{ text-decoration: none; color: #333; }}

.footnotes {{
    border-top: 1px solid #ddd;
    margin-top: 2em;
    padding-top: 1em;
    font-size: 0.9em;
    color: #666;
}}

@media print {{
    .no-print {{ display: none; }}
}}
"""
    
    async def convert(
        self,
        input_path: Path,
        output_path: Path,
        **kwargs: Any,
    ) -> ConversionResult:
        try:
            md_content = input_path.read_text(encoding="utf-8")
            html_content = self._markdown_to_html(md_content)
            
            font_config = FontConfiguration()
            html = HTML(string=html_content)

            css_list = []
            if self.config and self.config.css:
                css_list.append(CSS(string=self.config.css, font_config=font_config))

            document = html.render(font_config=font_config, stylesheets=css_list)
            document.write_pdf(target=str(output_path))

            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata={"pages": len(document.pages)}
            )
        except Exception as e:  # noqa: BLE001 - converters must not crash, errors go to ConversionResult
            return ConversionResult(success=False, error=str(e))


def register(registry: ConverterRegistry) -> None:
    """Register the PDF converter."""
    config = settings.pdf if settings.pdf.enabled else None
    registry.register(PDFConverter(config))