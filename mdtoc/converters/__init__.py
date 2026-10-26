from .base import BaseConverter, ConversionResult, ConverterRegistry, registry
from .docx import register as register_docx
from .pdf import register as register_pdf
from .png import register as register_png
from .txt import register as register_txt


def register_all(target: ConverterRegistry | None = None) -> ConverterRegistry:
    """Register all built-in converters.

    Registers into (and returns) the module-level ``registry`` singleton
    by default so custom converters registered on it are visible to the
    service. Pass a custom registry to get an isolated set.
    """
    if target is None:
        target = registry

    register_pdf(target)
    register_png(target)
    register_docx(target)
    register_txt(target)

    return target


__all__ = [
    "BaseConverter",
    "ConversionResult",
    "ConverterRegistry",
    "register_all",
    "registry",
]