"""ShareLog Scrub: local, explicit-input text redaction."""
from .core import ScrubResult, ScrubSummary, scrub_text

__all__ = ["ScrubResult", "ScrubSummary", "scrub_text"]
__version__ = "0.2.0"
