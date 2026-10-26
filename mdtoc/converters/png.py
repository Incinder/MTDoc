from pathlib import Path
from typing import Any

import markdown
import pypdfium2 as pdfium
from PIL import Image
from weasyprint import HTML
from weasyprint.text.fonts import FontConfiguration

from ..config import settings
from .base import BaseConverter, ConversionResult, ConverterRegistry


class PNGConverter(BaseConverter):
    """Convert Markdown to PNG: WeasyPrint renders the layout, pypdfium2 rasterizes."""

    @property
    def name(self) -> str:
        return "png"

    @property
    def output_extension(self) -> str:
        return ".png"

    @property
    def supported_input_extensions(self) -> list[str]:
        return [".md", ".markdown", ".txt"]

    def _get_doc_title(self, md: markdown.Markdown, default: str = "Document") -> str:
        meta = getattr(md, "Meta", None) or {}
        titles = meta.get("title") or [default]
        return str(titles[0])

    def _markdown_to_html(self, md_content: str) -> str:
        """Convert Markdown to HTML."""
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
            }
        )
        html = md.convert(md_content)
        title = self._get_doc_title(md)
        return f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{title}</title>
    <style>
        {self._get_default_css()}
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
        """Get default CSS for PNG output.

        Page width is expressed in PDF points derived from the configured pixel
        width and DPI, so the rendered bitmap comes out at ``width`` pixels.
        """
        width = self.config.width if self.config else 1200
        dpi = self.config.dpi if self.config else 150
        bg = self.config.background if self.config else "white"
        page_width_pt = round(width * 72 / dpi, 2)

        return f"""
@page {{
    size: {page_width_pt}pt;
    margin: 0;
}}

* {{
    box-sizing: border-box;
}}

body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
    line-height: 1.6;
    color: #333;
    background: {bg};
    width: 100%;
    padding: 40px;
    margin: 0;
}}

.container {{
    max-width: 100%;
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

p {{ margin: 0.8em 0; }}

code {{
    font-family: 'SF Mono', 'Monaco', 'Inconsolata', 'Fira Mono', monospace;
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

th {{ background: #f4f4f4; font-weight: 600; }}
tr:nth-child(even) {{ background: #fafafa; }}

img {{ max-width: 100%; height: auto; display: block; margin: 1em auto; page-break-inside: avoid; }}

ul, ol {{ margin: 0.8em 0; padding-left: 2em; }}
li {{ margin: 0.3em 0; }}

hr {{ border: none; border-top: 2px solid #eee; margin: 2em 0; }}

a {{ color: #0366d6; text-decoration: none; }}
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
            # Render to PDF bytes, then rasterize (write_png was removed from WeasyPrint).
            pdf_bytes = html.write_pdf(target=None, font_config=font_config)

            pdf = pdfium.PdfDocument(pdf_bytes)
            scale = (self.config.dpi if self.config else 150) / 72.0
            try:
                bitmaps = [page.render(scale=scale).to_pil() for page in pdf]
            finally:
                pdf.close()

            if not bitmaps:
                return ConversionResult(success=False, error="Render produced no pages")

            bg = self.config.background if self.config else "white"
            if len(bitmaps) == 1:
                img = bitmaps[0].convert("RGB")
            else:
                total_height = sum(b.height for b in bitmaps)
                img = Image.new("RGB", (bitmaps[0].width, total_height), bg)
                offset = 0
                for bitmap in bitmaps:
                    img.paste(bitmap.convert("RGB"), (0, offset))
                    offset += bitmap.height

            # If a target height is configured and the image is taller, crop to it.
            if self.config and self.config.height and img.height > self.config.height:
                img = img.crop((0, 0, img.width, self.config.height))

            img.save(output_path, "PNG", optimize=True)

            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata={"width": img.width, "height": img.height}
            )
        except Exception as e:  # noqa: BLE001 - converters must not crash, errors go to ConversionResult
            return ConversionResult(success=False, error=str(e))


def register(registry: ConverterRegistry) -> None:
    """Register the PNG converter."""
    config = settings.png if settings.png.enabled else None
    registry.register(PNGConverter(config))
