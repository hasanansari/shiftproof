"""A rule registers when its module is imported, so each one is imported here."""

from shiftproof.rules import breaks, daily_rest, weekly_rest, young_hours

__all__ = ["breaks", "daily_rest", "weekly_rest", "young_hours"]
