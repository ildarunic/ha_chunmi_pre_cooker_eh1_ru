"""Shared entity helpers for the Chunmi cooker integration."""

from __future__ import annotations


class ChunmiLockableEntity:
    """Mixin for controls that must not change while a program is running.

    Home Assistant renders an unavailable entity greyed out and blocks the
    control, so the dashboard can keep the settings visible instead of hiding
    them: the values stay on screen, but they cannot be edited.
    """

    @property
    def available(self) -> bool:
        """Return False while an active program locks the settings."""
        return super().available and not self.coordinator.controls_locked
