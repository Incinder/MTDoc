# mdtoc - Universal Markdown Converter

A powerful, extensible Markdown converter with support for multiple output formats and MCP (Model Context Protocol) server for AI agent integration.

## Features

- **Multiple Output Formats**: PDF, PNG, DOCX, TXT (extensible for more)
- **MCP Server**: Native integration with AI agents (Claude, etc.)
- **CLI Interface**: Easy command-line usage
- **Extensible Architecture**: Add custom converters easily
- **Batch Processing**: Convert directories or multiple formats at once
- **Configuration**: YAML-based configuration

## Installation

```bash
pip install mdtoc
```

Or install from source:

```bash
git clone https://github.com/yourusername/mdtoc
cd mdtoc
pip install -e .
```

To install only the dependencies (e.g. to run from a checkout without installing the package):

```bash
pip install -r requirements.txt       # runtime
pip install -r requirements-dev.txt   # runtime + test/lint tooling
```

## Quick Start

### CLI Usage

```bash
# Convert to PDF
mdtoc convert document.md -f pdf

# Convert to multiple formats
mdtoc batch document.md -f pdf -f png -f docx

# Convert all markdown files in a directory
mdtoc directory ./docs -f pdf

# List available formats
mdtoc formats

# Get file info
mdtoc info document.md

# Initialize config
mdtoc init
```

### MCP Server (for AI Agents)

Add to your MCP client configuration:

```json
{
  "mcpServers": {
    "mdtoc": {
      "command": "mdtoc",
      "args": ["mcp-server"]
    }
  }
}
```

Available MCP tools:
- `convert_markdown` - Convert single file to format
- `convert_markdown_batch` - Convert to multiple formats
- `convert_directory` - Convert all files in directory
- `list_formats` - List available formats
- `get_file_info` - Get file metadata

### Python API

```python
import asyncio
from pathlib import Path
from mdtoc import service

async def main():
    # Convert to PDF
    result = await service.convert_file(Path("doc.md"), "pdf")
    
    # Convert to multiple formats
    results = await service.convert_to_all(Path("doc.md"), formats=["pdf", "png", "docx"])
    
    # Convert directory
    results = await service.convert_directory(Path("./docs"), "pdf")

asyncio.run(main())
```

## Configuration

Settings are resolved from (in order): environment variables (`MDTOC_` prefix, e.g. `MDTOC_OUTPUT_DIR=./out`, `MDTOC_PDF__PAGE_SIZE=Letter`), then a YAML file selected by the `MDTOC_CONFIG` environment variable or `mdtoc.yaml` in the current directory.

Create a config file with `mdtoc init`:

```yaml
output_dir: "./output"
temp_dir: "/tmp/mdtoc"

pdf:
  enabled: true
  page_size: "A4"
  margin_top: "2cm"
  margin_bottom: "2cm"
  margin_left: "2cm"
  margin_right: "2cm"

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
  style_map: {}

txt:
  enabled: true
  wrap_width: 80
  preserve_linebreaks: true
```

## Extending with Custom Converters

```python
from mdtoc import BaseConverter, ConversionResult, registry
from pathlib import Path

class MyCustomConverter(BaseConverter):
    @property
    def name(self) -> str:
        return "custom"
    
    @property
    def output_extension(self) -> str:
        return ".custom"
    
    @property
    def supported_input_extensions(self) -> list[str]:
        return [".md", ".markdown"]
    
    async def convert(self, input_path: Path, output_path: Path, **kwargs) -> ConversionResult:
        # Your conversion logic here
        return ConversionResult(success=True, output_path=output_path)

# Register
registry.register(MyCustomConverter())
```

## Supported Formats

| Format | Extension | Description |
|--------|-----------|-------------|
| PDF | `.pdf` | High-quality PDF via WeasyPrint |
| PNG | `.png` | Image render via WeasyPrint + Pillow |
| DOCX | `.docx` | Microsoft Word via python-docx |
| TXT | `.txt` | Plain text extraction |

## Requirements

- Python 3.10+
- System dependencies for WeasyPrint (cairo, pango, gdk-pixbuf)

### Ubuntu/Debian
```bash
sudo apt-get install libcairo2 libpango-1.0-0 libgdk-pixbuf-2.0-0
```

### macOS
```bash
brew install cairo pango gdk-pixbuf
```

## License

MIT