import re
import textwrap
from pathlib import Path
from typing import Any

from ..config import settings
from .base import BaseConverter, ConversionResult, ConverterRegistry


class TXTConverter(BaseConverter):
    """Convert Markdown to plain text."""
    
    @property
    def name(self) -> str:
        return "txt"
    
    @property
    def output_extension(self) -> str:
        return ".txt"
    
    @property
    def supported_input_extensions(self) -> list[str]:
        return [".md", ".markdown", ".txt"]
    
    def _markdown_to_text(self, md_content: str) -> str:
        """Convert Markdown to plain text."""
        lines = md_content.split("\n")
        output = []
        in_code_block = False
        
        for line in lines:
            stripped = line.lstrip()
            
            if stripped.startswith("```"):
                if in_code_block:
                    in_code_block = False
                    output.append("")
                else:
                    in_code_block = True
                continue
            
            if in_code_block:
                output.append(line)
                continue
            
            if stripped.startswith("#"):
                level = len(stripped) - len(stripped.lstrip("#"))
                text = stripped.lstrip("#").strip()
                if level == 1:
                    output.append("\n" + text + "\n" + "=" * len(text))
                elif level == 2:
                    output.append("\n" + text + "\n" + "-" * len(text))
                else:
                    output.append("\n" + text.upper())
                output.append("")
                continue
            
            if stripped.startswith(("*", "-", "+")) and stripped[1:2] in [" ", "\t"]:
                indent = len(line) - len(stripped)
                text = stripped[1:].strip()
                output.append(" " * indent + "• " + text)
                continue
            
            match = re.match(r"^(\d+)\.\s+", stripped)
            if match:
                indent = len(line) - len(stripped)
                num = match.group(1)
                text = stripped[match.end():].strip()
                output.append(" " * indent + f"{num}. {text}")
                continue
            
            if stripped.startswith(">"):
                text = stripped[1:].strip()
                output.append("│ " + textwrap.fill(text, width=76, subsequent_indent="│ "))
                continue
            
            if stripped.startswith(("---", "***")):
                output.append("\n" + "─" * 80 + "\n")
                continue
            
            if stripped.startswith("|"):
                parts = [p.strip() for p in stripped.split("|")[1:-1]]
                if parts and not all(re.match(r"^[-:]+$", p) for p in parts):
                    output.append(" | ".join(parts))
                continue
            
            if not stripped:
                output.append("")
                continue
            
            text = line
            text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)
            text = re.sub(r"__(.+?)__", r"\1", text)
            text = re.sub(r"\*(.+?)\*", r"\1", text)
            text = re.sub(r"_(.+?)_", r"\1", text)
            text = re.sub(r"`(.+?)`", r"\1", text)
            text = re.sub(r"\[(.+?)\]\(.+?\)", r"\1", text)
            text = re.sub(r"!\[(.+?)\]\(.+?\)", r"[Image: \1]", text)
            
            if self.config and self.config.wrap_width > 0 and not in_code_block:
                text = textwrap.fill(
                    text,
                    width=self.config.wrap_width,
                    break_long_words=False,
                    break_on_hyphens=False
                )
            
            output.append(text)
        
        return "\n".join(output)
    
    async def convert(
        self,
        input_path: Path,
        output_path: Path,
        **kwargs: Any,
    ) -> ConversionResult:
        try:
            md_content = input_path.read_text(encoding="utf-8")
            text_content = self._markdown_to_text(md_content)
            
            output_path.write_text(text_content, encoding="utf-8")
            
            return ConversionResult(
                success=True,
                output_path=output_path,
                metadata={"chars": len(text_content), "lines": len(text_content.split("\n"))}
            )
        except Exception as e:  # noqa: BLE001 - converters must not crash, errors go to ConversionResult
            return ConversionResult(success=False, error=str(e))


def register(registry: ConverterRegistry) -> None:
    """Register the TXT converter."""
    config = settings.txt if settings.txt.enabled else None
    registry.register(TXTConverter(config))