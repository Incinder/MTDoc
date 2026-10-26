import json
from pathlib import Path

from mcp.server.mcpserver import MCPServer

from . import __version__
from .service import ConversionResult, ConvertOptions, service

mcp = MCPServer(
    name="mdtoc",
    title="mdtoc - Universal Markdown Converter",
    version=__version__,
    instructions="Convert Markdown files to PDF, PNG, DOCX, or TXT.",
)


@mcp.tool()
async def convert_markdown(
    input_path: str,
    format: str,
    output_path: str | None = None,
    output_dir: str | None = None,
    overwrite: bool = False,
) -> str:
    """Convert a Markdown file to another format.

    Args:
        input_path: Path to the input Markdown file.
        format: Output format (see list_formats for available formats).
        output_path: Optional output file path.
        output_dir: Optional output directory.
        overwrite: Overwrite existing output files.

    Returns:
        JSON object with success flag, output_path and metadata, or an error.
    """
    _path = Path(input_path)
    if not _path.exists():
        return _error(f"Input file not found: {input_path}")

    options = ConvertOptions(
        output_dir=Path(output_dir) if output_dir else None,
        overwrite=overwrite,
    )
    result = await service.convert_file(
        _path, format, Path(output_path) if output_path else None, options
    )
    if result.success:
        return json.dumps(
            {
                "success": True,
                "output_path": str(result.output_path),
                "metadata": result.metadata,
            },
            indent=2,
        )
    return _error(result.error or "Conversion failed")


@mcp.tool()
async def convert_markdown_batch(
    input_path: str,
    formats: list[str] | None = None,
    output_dir: str | None = None,
    overwrite: bool = False,
) -> str:
    """Convert a Markdown file to multiple formats (all formats if not specified).

    Args:
        input_path: Path to the input Markdown file.
        formats: List of output formats (defaults to all available).
        output_dir: Optional output directory.
        overwrite: Overwrite existing output files.

    Returns:
        JSON object mapping format name to its conversion result.
    """
    _path = Path(input_path)
    if not _path.exists():
        return _error(f"Input file not found: {input_path}")

    results = await service.convert_to_all(
        _path,
        output_dir=Path(output_dir) if output_dir else None,
        formats=formats,
        overwrite=overwrite,
    )
    return _results_json(results)


@mcp.tool()
async def convert_directory(
    input_dir: str,
    format: str,
    output_dir: str | None = None,
    recursive: bool = True,
    overwrite: bool = False,
) -> str:
    """Convert all Markdown files in a directory.

    Args:
        input_dir: Path to the directory containing Markdown files.
        format: Output format (see list_formats for available formats).
        output_dir: Optional output directory.
        recursive: Search subdirectories recursively.
        overwrite: Overwrite existing output files.

    Returns:
        JSON object mapping file path to its conversion result.
    """
    _dir = Path(input_dir)
    if not _dir.is_dir():
        return _error(f"Input directory not found: {input_dir}")

    results = await service.convert_directory(
        _dir,
        format,
        output_dir=Path(output_dir) if output_dir else None,
        recursive=recursive,
        overwrite=overwrite,
    )
    return _results_json(results)


@mcp.tool()
def list_formats() -> str:
    """List all available output formats with their extensions."""
    return json.dumps(service.list_formats(), indent=2)


@mcp.tool()
async def get_file_info(input_path: str) -> str:
    """Get information about a Markdown file (size, lines, metadata).

    Args:
        input_path: Path to the Markdown file.

    Returns:
        JSON object with file metadata, or an error if the file is missing.
    """
    _path = Path(input_path)
    if not _path.exists():
        return _error(f"File not found: {input_path}")

    import markdown

    stat = _path.stat()
    content = _path.read_text(encoding="utf-8")
    lines = content.split("\n")

    md = markdown.Markdown(extensions=["meta", "toc"])
    md.convert(content)
    meta = getattr(md, "Meta", None) or {}

    return json.dumps(
        {
            "path": str(_path),
            "size": stat.st_size,
            "modified": stat.st_mtime,
            "lines": len(lines),
            "chars": len(content),
            "meta": meta,
            "has_toc": "[TOC]" in content,
        },
        indent=2,
    )


def _error(message: str) -> str:
    return json.dumps({"success": False, "error": message}, indent=2)


def _result_json(result: ConversionResult) -> str:
    return json.dumps(
        {
            "success": result.success,
            "output_path": str(result.output_path) if result.output_path else None,
            "error": result.error,
            "metadata": result.metadata,
        },
        indent=2,
    )


def _results_json(results: dict) -> str:
    return json.dumps(
        {
            key: {
                "success": result.success,
                "output_path": str(result.output_path) if result.output_path else None,
                "error": result.error,
                "metadata": result.metadata,
            }
            for key, result in results.items()
        },
        indent=2,
    )


def run_server() -> None:
    """Run the MCP server in stdio mode (for agent integration).

    Delegate to run_server with stdio transport.
    """
    mcp.run()  # stdio transport is the default


if __name__ == "__main__":
    run_server()
