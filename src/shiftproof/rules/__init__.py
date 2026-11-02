"""A rule registers when its module is imported, so each one is imported here."""

from shiftproof.rules import daily_rest

__all__ = ["daily_rest"]
