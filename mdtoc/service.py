from dataclasses import dataclass
from pathlib import Path

from .config import settings
from .converters import BaseConverter, ConversionResult, register_all


@dataclass
class ConvertOptions:
    """Options for conversion."""
    output_dir: Path | None = None
    formats: list[str] | None = None
    overwrite: bool = False


class MarkdownConverterService:
    """Main service for converting Markdown files."""

    def __init__(self) -> None:
        self.registry = register_all()

    def list_formats(self) -> list[dict]:
        """List all available output formats."""
        return [
            {
                "name": c.name,
                "extension": c.output_extension,
                "input_extensions": c.supported_input_extensions,
            }
            for c in self.registry.list_converters()
        ]
    
    async def convert_file(self,
        input_path: Path,
        format_name: str,
        output_path: Path | None = None,
        options: ConvertOptions | None = None,
        output_dir: Path | None = None,
        overwrite: bool = False,
    ) -> ConversionResult:
        """Convert a single file to specified format."""
        if options is None:
            options = ConvertOptions(output_dir=output_dir, overwrite=overwrite)

        converter = self.registry.get(format_name)
        if not converter:
            return ConversionResult(
                success=False,
                error=f"Unknown format: {format_name}. Available: {[c.name for c in self.registry.list_converters()]}"
            )
        
        if not converter.validate_input(input_path):
            return ConversionResult(
                success=False,
                error=f"Input file extension not supported for {format_name}"
            )

        output_dir = options.output_dir or settings.output_dir
        output_dir.mkdir(parents=True, exist_ok=True)
        
        if output_path is None:
            output_path = converter.get_output_path(input_path, output_dir)
        
        if output_path.exists() and not options.overwrite:
            return ConversionResult(
                success=False,
                error=f"Output file exists: {output_path}. Use overwrite=True to replace."
            )
        
        result = await converter.convert(input_path, output_path)
        return result
    
    async def convert_to_all(
        self,
        input_path: Path,
        output_dir: Path | None = None,
        formats: list[str] | None = None,
        overwrite: bool = False,
    ) -> dict[str, ConversionResult]:
        """Convert a file to multiple formats."""
        if formats is None:
            formats = [c.name for c in self.registry.list_converters()]
        
        results = {}
        options = ConvertOptions(output_dir=output_dir, overwrite=overwrite)
        
        for fmt in formats:
            results[fmt] = await self.convert_file(input_path, fmt, options=options)
        
        return results
    
    async def convert_directory(
        self,
        input_dir: Path,
        format_name: str,
        output_dir: Path | None = None,
        recursive: bool = True,
        overwrite: bool = False,
    ) -> dict[Path, ConversionResult]:
        """Convert all Markdown files in a directory.

        When ``recursive`` is set, the subdirectory layout of ``input_dir`` is
        mirrored under the output directory so files sharing a name in
        different folders do not collide.
        """
        md_files = sorted(input_dir.glob("**/*.md" if recursive else "*.md"))
        md_files += sorted(input_dir.glob("**/*.markdown" if recursive else "*.markdown"))

        output_root = output_dir or settings.output_dir

        results = {}
        for md_file in md_files:
            file_output_dir = output_root
            if recursive:
                file_output_dir = output_root / md_file.parent.relative_to(input_dir)
            options = ConvertOptions(output_dir=file_output_dir, overwrite=overwrite)
            results[md_file] = await self.convert_file(md_file, format_name, options=options)

        return results
    
    def register_converter(self, converter: BaseConverter) -> None:
        """Register a custom converter."""
        self.registry.register(converter)
    
    def unregister_converter(self, name: str) -> None:
        """Unregister a converter."""
        self.registry.unregister(name)


service = MarkdownConverterService()