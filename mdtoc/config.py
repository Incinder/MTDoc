import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConverterConfig(BaseModel):
    """Configuration for individual converters."""
    enabled: bool = True
    options: dict = Field(default_factory=dict)


class PDFConfig(ConverterConfig):
    """PDF converter configuration."""
    page_size: Literal["A4", "Letter", "Legal"] = "A4"
    margin_top: str = "2cm"
    margin_bottom: str = "2cm"
    margin_left: str = "2cm"
    margin_right: str = "2cm"
    css: str | None = None


class PNGConfig(ConverterConfig):
    """PNG converter configuration."""
    width: int = 1200
    height: int = 1600
    dpi: int = 150
    background: str = "white"
    quality: int = 95


class DOCXConfig(ConverterConfig):
    """DOCX converter configuration."""
    template: str | None = None
    style_map: dict = Field(default_factory=dict)


class TXTConfig(ConverterConfig):
    """TXT converter configuration."""
    wrap_width: int = 80
    preserve_linebreaks: bool = True


class Settings(BaseSettings):
    """Application settings."""
    output_dir: Path = Path("./output")
    temp_dir: Path = Path("/tmp/mdtoc")

    pdf: PDFConfig = Field(default_factory=PDFConfig)
    png: PNGConfig = Field(default_factory=PNGConfig)
    docx: DOCXConfig = Field(default_factory=DOCXConfig)
    txt: TXTConfig = Field(default_factory=TXTConfig)

    model_config = SettingsConfigDict(env_prefix="MDTOC_", env_nested_delimiter="__")


def _discover_config_file() -> Path | None:
    """Find the YAML config file: MDTOC_CONFIG env var, then ./mdtoc.yaml."""
    env_path = os.environ.get("MDTOC_CONFIG")
    if env_path:
        candidate = Path(env_path)
        return candidate if candidate.is_file() else None
    default = Path("mdtoc.yaml")
    return default if default.is_file() else None


def _load_yaml_settings() -> dict:
    """Load configuration from a YAML file if one is present."""
    config_file = _discover_config_file()
    if config_file is None:
        return {}
    try:
        data = yaml.safe_load(config_file.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as e:
        raise ValueError(f"Invalid YAML in config file {config_file}: {e}") from e
    return {k: v for k, v in data.items() if k in Settings.model_fields}


settings = Settings(**_load_yaml_settings())