"""Centralized theme constants for the House Price Tool GUI.

All visual tokens (colours, fonts, layout metrics) live here so they can be
shared across GUI modules without scattering magic strings.
"""

from __future__ import annotations


class Colors:
    """Application colour palette."""

    # ── Backgrounds ──────────────────────────────────────────────────
    BG_PAGE = "#F7F8FA"
    BG_SURFACE = "#FFFFFF"

    # ── Borders & dividers ───────────────────────────────────────────
    BORDER = "#EDF1F4"
    DIVIDER = "#EFF3F6"
    BORDER_BUTTON = "#D6E0E6"

    # ── Text ─────────────────────────────────────────────────────────
    TEXT_PRIMARY = "#172033"
    TEXT_SECONDARY = "#475467"
    TEXT_MUTED = "#667085"
    TEXT_DISABLED = "#98A2B3"
    TEXT_HEADING = "#253044"
    TEXT_LOG = "#344054"

    # ── Accent / brand ───────────────────────────────────────────────
    ACCENT = "#0F766E"
    ACCENT_HOVER = "#066D70"
    ACCENT_BUTTON = "#2F7D7A"
    ACCENT_BUTTON_HOVER = "#276E6B"
    ACCENT_OUTLINE_TEXT = "#2F6F7A"
    ACCENT_OUTLINE_HOVER = "#F7FAFA"

    # ── Step indicator ───────────────────────────────────────────────
    STEP_INACTIVE_BG = "#EEF2F6"
    STEP_INACTIVE_FG = "#98A2B3"
    STEP_DONE_BG = "#DDF4EF"
    STEP_DONE_FG = "#0F766E"

    # ── Status bar / tags ────────────────────────────────────────────
    STATUS_BG = "#EAF7F4"
    STATUS_FG = "#0F766E"

    # ── Disabled state ───────────────────────────────────────────────
    DISABLED_BG = "#EEF2F6"
    DISABLED_BORDER = "#D0D5DD"
    DISABLED_TEXT = "#98A2B3"

    # ── Treeview ─────────────────────────────────────────────────────
    ROW_ODD = "#FFFFFF"
    ROW_EVEN = "#F8FAFC"


class Fonts:
    """Font tuples used throughout the GUI."""

    TITLE = ("PingFang SC", 20, "bold")
    HEADING = ("PingFang SC", 13, "bold")
    BODY = ("PingFang SC", 12)
    BODY_BOLD = ("PingFang SC", 12, "bold")
    SMALL = ("PingFang SC", 11)
    SMALL_BOLD = ("PingFang SC", 11, "bold")
    CAPTION = ("PingFang SC", 10)
    CAPTION_BOLD = ("PingFang SC", 10, "bold")


class Layout:
    """Sizing and spacing constants."""

    WINDOW_SIZE = "1280x840"
    MIN_WIDTH = 1120
    MIN_HEIGHT = 740
    CARD_PADX = 22
    CARD_PADY = 18
    CONTENT_PADX = 20
    CONTENT_PADY = 12
    HEADER_HEIGHT = 88
    HEADER_PADX = 24
    BTN_PRIMARY_HEIGHT = 44
    BTN_OUTLINE_HEIGHT = 40
    BTN_RADIUS = 8
    BTN_MIN_WIDTH = 168
    PROGRESS_LENGTH = 460
