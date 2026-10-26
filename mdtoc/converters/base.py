from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class ConversionResult:
    """Result of a conversion operation."""
    success: bool
    output_path: Path | None = None
    error: str | None = None
    metadata: dict[str, Any] | None = None
    
    def __post_init__(self) -> None:
        if self.metadata is None:
            self.metadata = {}


class BaseConverter(ABC):
    """Abstract base class for all converters."""
    
    def __init__(self, config: Any = None):
        self.config = config
    
    @property
    @abstractmethod
    def name(self) -> str:
        """Unique name of the converter."""
    
    @property
    @abstractmethod
    def output_extension(self) -> str:
        """File extension for output (including dot)."""
    
    @property
    @abstractmethod
    def supported_input_extensions(self) -> list[str]:
        """List of supported input extensions."""
    
    @abstractmethod
    async def convert(
        self,
        input_path: Path,
        output_path: Path,
        **kwargs: Any,
    ) -> ConversionResult:
        """Convert input file to output format."""
    
    def validate_input(self, input_path: Path) -> bool:
        """Validate if input file can be converted."""
        return input_path.suffix.lower() in self.supported_input_extensions
    
    def get_output_path(self, input_path: Path, output_dir: Path) -> Path:
        """Generate output path from input path."""
        stem = input_path.stem
        return output_dir / f"{stem}{self.output_extension}"


class ConverterRegistry:
    """Registry for managing converters."""
    
    def __init__(self) -> None:
        self._converters: dict[str, BaseConverter] = {}
    
    def register(self, converter: BaseConverter) -> None:
        """Register a converter."""
        self._converters[converter.name] = converter
    
    def unregister(self, name: str) -> None:
        """Unregister a converter."""
        self._converters.pop(name, None)
    
    def get(self, name: str) -> BaseConverter | None:
        """Get a converter by name."""
        return self._converters.get(name)
    
    def list_converters(self) -> list[BaseConverter]:
        """List all registered converters."""
        return list(self._converters.values())
    
    def get_by_extension(self, extension: str) -> BaseConverter | None:
        """Get converter by output extension."""
        for converter in self._converters.values():
            if converter.output_extension == extension:
                return converter
        return None


registry = ConverterRegistry()