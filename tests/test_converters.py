import tempfile
from pathlib import Path

import pytest

from mdtoc import service
from mdtoc.config import settings
from mdtoc.converters import registry


@pytest.fixture
def sample_md():
    return """# Test Document

This is a **test** document with *markdown* content.

## Section 1

- Item 1
- Item 2
- Item 3

## Section 2

```python
def hello():
    print("Hello, World!")
```

| Column 1 | Column 2 |
|----------|----------|
| Cell 1   | Cell 2   |
| Cell 3   | Cell 4   |

> This is a blockquote.

[Link](https://example.com)
"""


@pytest.fixture
def temp_md_file(sample_md):
    with tempfile.NamedTemporaryFile(mode='w', suffix='.md', delete=False) as f:
        f.write(sample_md)
        name = f.name
    # Close the file before yielding so buffered writes are flushed to disk.
    yield Path(name)
    Path(name).unlink(missing_ok=True)


@pytest.fixture
def temp_output_dir():
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


class TestRegistry:
    def test_registry_has_converters(self):
        converters = registry.list_converters()
        assert len(converters) >= 4
        names = {c.name for c in converters}
        assert "pdf" in names
        assert "png" in names
        assert "docx" in names
        assert "txt" in names
    
    def test_get_converter(self):
        pdf = registry.get("pdf")
        assert pdf is not None
        assert pdf.name == "pdf"
        assert pdf.output_extension == ".pdf"
    
    def test_get_by_extension(self):
        pdf = registry.get_by_extension(".pdf")
        assert pdf is not None
        assert pdf.name == "pdf"


class TestTXTConverter:
    @pytest.mark.asyncio
    async def test_convert_to_txt(self, temp_md_file, temp_output_dir):
        result = await service.convert_file(temp_md_file, "txt", output_dir=temp_output_dir)
        assert result.success
        assert result.output_path.exists()
        assert result.output_path.suffix == ".txt"

        content = result.output_path.read_text()
        assert "Test Document" in content
        assert "Item 1" in content
        assert "hello()" in content

    @pytest.mark.asyncio
    async def test_convert_with_custom_output_path(self, temp_md_file, temp_output_dir):
        custom_path = temp_output_dir / "custom_name.txt"
        result = await service.convert_file(temp_md_file, "txt", output_path=custom_path)
        assert result.success
        assert result.output_path == custom_path


class TestPDFConverter:
    @pytest.mark.asyncio
    async def test_convert_to_pdf(self, temp_md_file, temp_output_dir):
        result = await service.convert_file(temp_md_file, "pdf", output_dir=temp_output_dir)
        assert result.success, result.error
        assert result.output_path.exists()
        assert result.output_path.suffix == ".pdf"
        assert result.metadata.get("pages", 0) >= 1

        # Verify a valid PDF (magic header)
        header = result.output_path.read_bytes()[:5]
        assert header == b"%PDF-"

    @pytest.mark.asyncio
    async def test_convert_md_with_frontmatter_to_pdf(self, temp_output_dir):
        md_file = temp_output_dir / "frontmatter.md"
        md_file.write_text("---\ntitle: My Title\n---\n\n# Heading\n\nBody")
        result = await service.convert_file(md_file, "pdf", output_dir=temp_output_dir)
        assert result.success, result.error


class TestPNGConverter:
    @pytest.mark.asyncio
    async def test_convert_to_png(self, temp_md_file, temp_output_dir):
        result = await service.convert_file(temp_md_file, "png", output_dir=temp_output_dir)
        assert result.success, result.error
        assert result.output_path.exists()
        assert result.output_path.suffix == ".png"

        from PIL import Image
        img = Image.open(result.output_path)
        assert img.format == "PNG"
        assert img.width > 0
        assert img.height > 0

    @pytest.mark.asyncio
    async def test_png_height_crop(self, temp_output_dir):
        md_file = temp_output_dir / "long.md"
        md_file.write_text("# Long\n\n" + "\n\n".join(f"Paragraph {i}" for i in range(100)))
        result = await service.convert_file(md_file, "png", output_dir=temp_output_dir)
        assert result.success, result.error
        assert result.metadata["height"] <= settings.png.height


class TestDOCXConverter:
    @pytest.mark.asyncio
    async def test_convert_to_docx(self, temp_md_file, temp_output_dir):
        result = await service.convert_file(temp_md_file, "docx", output_dir=temp_output_dir)
        assert result.success
        assert result.output_path.exists()
        assert result.output_path.suffix == ".docx"

        # Verify docx can be opened
        from docx import Document
        doc = Document(result.output_path)
        assert len(doc.paragraphs) > 0
        text = "\n".join(p.text for p in doc.paragraphs)
        assert "Test Document" in text


class TestService:
    @pytest.mark.asyncio
    async def test_convert_to_all(self, temp_md_file, temp_output_dir):
        results = await service.convert_to_all(
            temp_md_file,
            output_dir=temp_output_dir,
            formats=["txt", "docx"]
        )

        assert "txt" in results
        assert "docx" in results
        assert results["txt"].success
        assert results["docx"].success

    @pytest.mark.asyncio
    async def test_list_formats(self):
        formats = service.list_formats()
        assert len(formats) >= 4
        names = {f["name"] for f in formats}
        assert "pdf" in names
        assert "png" in names
        assert "docx" in names
        assert "txt" in names

    @pytest.mark.asyncio
    async def test_convert_nonexistent_file(self, temp_output_dir):
        result = await service.convert_file(
            Path("/nonexistent/file.md"),
            "txt",
            output_dir=temp_output_dir
        )
        assert not result.success
        assert "not found" in result.error.lower() or "no such file" in result.error.lower()

    @pytest.mark.asyncio
    async def test_convert_invalid_format(self, temp_md_file, temp_output_dir):
        result = await service.convert_file(temp_md_file, "invalid_format", output_dir=temp_output_dir)
        assert not result.success
        assert "unknown format" in result.error.lower()

    @pytest.mark.asyncio
    async def test_overwrite_protection(self, temp_md_file, temp_output_dir):
        first = await service.convert_file(temp_md_file, "txt", output_dir=temp_output_dir)
        assert first.success

        # Without overwrite -> failure
        second = await service.convert_file(temp_md_file, "txt", output_dir=temp_output_dir)
        assert not second.success
        assert "exists" in second.error.lower()

        # With overwrite -> success
        third = await service.convert_file(temp_md_file, "txt", output_dir=temp_output_dir, overwrite=True)
        assert third.success

    @pytest.mark.asyncio
    async def test_unsupported_input_extension(self, temp_output_dir):
        img = temp_output_dir / "photo.jpg"
        img.write_bytes(b"\xff\xd8fake")
        result = await service.convert_file(img, "txt", output_dir=temp_output_dir)
        assert not result.success
        assert "not supported" in result.error.lower()


class TestDirectoryConversion:
    @pytest.mark.asyncio
    async def test_convert_directory(self, temp_output_dir):
        with tempfile.TemporaryDirectory() as d:
            input_dir = Path(d)
            
            # Create multiple markdown files
            (input_dir / "doc1.md").write_text("# Doc 1\n\nContent 1")
            (input_dir / "doc2.md").write_text("# Doc 2\n\nContent 2")
            subdir = input_dir / "subdir"
            subdir.mkdir()
            (subdir / "doc3.md").write_text("# Doc 3\n\nContent 3")
            
            results = await service.convert_directory(input_dir, "txt", output_dir=temp_output_dir)
            
            assert len(results) == 3
            for result in results.values():
                assert result.success
                assert result.output_path.exists()

            # Subdirectory layout is mirrored in the output directory.
            assert (temp_output_dir / "doc1.txt").exists()
            assert (temp_output_dir / "doc2.txt").exists()
            assert (temp_output_dir / "subdir" / "doc3.txt").exists()

    @pytest.mark.asyncio
    async def test_convert_directory_no_name_collision(self, temp_output_dir):
        with tempfile.TemporaryDirectory() as d:
            input_dir = Path(d)
            (input_dir / "guide.md").write_text("# Root guide")
            subdir = input_dir / "subdir"
            subdir.mkdir()
            (subdir / "guide.md").write_text("# Nested guide")

            results = await service.convert_directory(
                input_dir, "txt", output_dir=temp_output_dir, overwrite=True
            )

            assert len(results) == 2
            assert all(r.success for r in results.values())
            root_text = (temp_output_dir / "guide.txt").read_text()
            nested_text = (temp_output_dir / "subdir" / "guide.txt").read_text()
            assert "Root guide" in root_text
            assert "Nested guide" in nested_text
            assert root_text != nested_text


class TestConfig:
    def test_settings_load(self):
        assert settings.output_dir is not None
        assert settings.pdf.enabled is True
        assert settings.png.enabled is True
        assert settings.docx.enabled is True
        assert settings.txt.enabled is True

    def test_pdf_config(self):
        assert settings.pdf.page_size == "A4"
        assert settings.pdf.margin_top == "2cm"

    def test_png_config(self):
        assert settings.png.width == 1200
        assert settings.png.background == "white"

    def test_yaml_config_loading(self, tmp_path, monkeypatch):
        from mdtoc import config as config_module

        cfg = tmp_path / "custom.yaml"
        cfg.write_text("output_dir: ./custom-out\npng:\n  width: 800\n")
        monkeypatch.setenv("MDTOC_CONFIG", str(cfg))

        data = config_module._load_yaml_settings()
        assert data["output_dir"] == "./custom-out"
        assert data["png"] == {"width": 800}

    def test_yaml_unknown_keys_filtered(self, tmp_path, monkeypatch):
        from mdtoc import config as config_module

        cfg = tmp_path / "custom.yaml"
        cfg.write_text("unknown_key: true\noutput_dir: ./custom-out\n")
        monkeypatch.setenv("MDTOC_CONFIG", str(cfg))

        data = config_module._load_yaml_settings()
        assert data == {"output_dir": "./custom-out"}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])