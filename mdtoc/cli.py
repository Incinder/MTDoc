import asyncio
import sys
from pathlib import Path

import click
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from . import __version__
from .config import settings
from .service import ConversionResult, service

console = Console()


def print_result(result: ConversionResult, format_name: str, input_path: Path) -> None:
    """Print conversion result."""
    if result.success:
        console.print(f"[green]✓[/green] Converted to {format_name}: {result.output_path}")
        if result.metadata:
            for k, v in result.metadata.items():
                console.print(f"  {k}: {v}")
    else:
        console.print(f"[red]✗[/red] Failed to convert to {format_name}: {result.error}")


@click.group()
@click.version_option(version=__version__)
def cli() -> None:
    """mdtoc - Universal Markdown Converter with MCP Server"""


@cli.command()
@click.argument("input_path", type=click.Path(exists=True, path_type=Path))
@click.option("-f", "--format", "format_name", 
              type=click.Choice([c.name for c in service.registry.list_converters()]),
              required=True, help="Output format")
@click.option("-o", "--output", "output_path", type=click.Path(path_type=Path),
              help="Output file path")
@click.option("-d", "--output-dir", "output_dir", type=click.Path(path_type=Path),
              help="Output directory")
@click.option("--overwrite", is_flag=True, help="Overwrite existing files")
def convert(input_path: Path, format_name: str, output_path: Path | None,
            output_dir: Path | None, overwrite: bool) -> None:
    """Convert a Markdown file to another format."""

    async def _convert() -> bool:
        from .service import ConvertOptions
        options = ConvertOptions(output_dir=output_dir, overwrite=overwrite)
        result = await service.convert_file(input_path, format_name, output_path, options)
        print_result(result, format_name, input_path)
        return result.success
    
    success = asyncio.run(_convert())
    sys.exit(0 if success else 1)


@cli.command()
@click.argument("input_path", type=click.Path(exists=True, path_type=Path))
@click.option("-f", "--formats", "formats", multiple=True,
              type=click.Choice([c.name for c in service.registry.list_converters()]),
              help="Output formats (can be specified multiple times)")
@click.option("-d", "--output-dir", "output_dir", type=click.Path(path_type=Path),
              help="Output directory")
@click.option("--overwrite", is_flag=True, help="Overwrite existing files")
def batch(input_path: Path, formats: tuple, output_dir: Path | None, overwrite: bool) -> None:
    """Convert a Markdown file to multiple formats."""
    format_list = list(formats) if formats else None
    
    async def _batch() -> bool:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            progress.add_task("Converting...", total=None)
            results = await service.convert_to_all(input_path, output_dir, format_list, overwrite)
            
        for fmt, result in results.items():
            print_result(result, fmt, input_path)
        
        return all(r.success for r in results.values())
    
    success = asyncio.run(_batch())
    sys.exit(0 if success else 1)


@cli.command()
@click.argument("input_dir", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option("-f", "--format", "format_name",
              type=click.Choice([c.name for c in service.registry.list_converters()]),
              required=True, help="Output format")
@click.option("-d", "--output-dir", "output_dir", type=click.Path(path_type=Path),
              help="Output directory")
@click.option("--no-recursive", is_flag=True, help="Don't search recursively")
@click.option("--overwrite", is_flag=True, help="Overwrite existing files")
def directory(input_dir: Path, format_name: str, output_dir: Path | None,
              no_recursive: bool, overwrite: bool) -> None:
    """Convert all Markdown files in a directory."""
    
    async def _directory() -> bool:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            progress.add_task(f"Converting {format_name}...", total=None)
            results = await service.convert_directory(
                input_dir, format_name, output_dir, 
                recursive=not no_recursive, overwrite=overwrite
            )
        
        success_count = 0
        for input_path, result in results.items():
            print_result(result, format_name, input_path)
            if result.success:
                success_count += 1
        
        console.print(f"\n[bold]Converted {success_count}/{len(results)} files[/bold]")
        return success_count == len(results) and len(results) > 0
    
    success = asyncio.run(_directory())
    sys.exit(0 if success else 1)


@cli.command()
def formats() -> None:
    """List all available output formats."""
    table = Table(title="Available Output Formats")
    table.add_column("Name", style="cyan")
    table.add_column("Extension", style="green")
    table.add_column("Input Extensions", style="yellow")
    
    for fmt in service.list_formats():
        table.add_row(
            fmt["name"],
            fmt["extension"],
            ", ".join(fmt["input_extensions"])
        )
    
    console.print(table)


@cli.command()
@click.argument("input_path", type=click.Path(exists=True, path_type=Path))
def info(input_path: Path) -> None:
    """Get information about a Markdown file."""
    import markdown
    
    stat = input_path.stat()
    content = input_path.read_text(encoding="utf-8")
    lines = content.split("\n")
    
    md = markdown.Markdown(extensions=["meta", "toc"])
    md.convert(content)
    
    panel = Panel.fit(
        f"[bold]Path:[/bold] {input_path}\n"
        f"[bold]Size:[/bold] {stat.st_size} bytes\n"
        f"[bold]Lines:[/bold] {len(lines)}\n"
        f"[bold]Characters:[/bold] {len(content)}\n"
        f"[bold]Meta:[/bold] {md.Meta if hasattr(md, 'Meta') else 'None'}\n"
        f"[bold]Has TOC:[/bold] {'[TOC]' in content}",
        title="File Info",
        border_style="blue"
    )
    console.print(panel)


@cli.command()
def serve() -> None:
    """Deprecated alias for `mdtoc mcp-server` (stdio mode)."""
    console.print("[yellow]`serve` is deprecated. Running MCP stdio server — use: mdtoc mcp-server[/yellow]")
    from .mcp_server import run_server
    run_server()


@cli.command(name="mcp-server")
def mcp_server() -> None:
    """Run the MCP server (stdio mode for agent integration)."""
    from .mcp_server import run_server
    run_server()


@cli.command()
def init() -> None:
    """Initialize configuration file."""
    config_path = Path("mdtoc.yaml")
    if config_path.exists():
        console.print("[yellow]Configuration file already exists.[/yellow]")
        return
    
    config_content = f"""# mdtoc configuration
output_dir: "{settings.output_dir}"
temp_dir: "{settings.temp_dir}"

pdf:
  enabled: true
  page_size: "A4"
  margin_top: "2cm"
  margin_bottom: "2cm"
  margin_left: "2cm"
  margin_right: "2cm"
  css: ""

png:
  enabled: true
  width: 1200
  height: 1600
  dpi: 150
  background: "white"
  quality: 95

docx:
  enabled: true
  template: ""
  style_map: {{}}

txt:
  enabled: true
  wrap_width: 80
  preserve_linebreaks: true
"""
    config_path.write_text(config_content)
    console.print(f"[green]Created configuration file: {config_path}[/green]")


def main() -> None:
    """Main entry point."""
    cli()


if __name__ == "__main__":
    main()