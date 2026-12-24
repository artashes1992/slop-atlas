"""Slop Atlas: measured phrases that AI-written text uses far more often than human text."""

from .checker import Match, Report, check, detect_lang, load_atlas

__all__ = ["Match", "Report", "check", "detect_lang", "load_atlas"]
__version__ = "0.1.0"
