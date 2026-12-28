"""Constants and fixed option types for the dashboard.

Nothing here depends on Streamlit or on dashboard.py. The color tokens that
apply_theme() picks at runtime (INK_PRIMARY, CATEGORICAL, ...) stay there."""
import os
from collections.abc import Mapping
from enum import StrEnum
from typing import Final, TypedDict

# --- Paths ----------------------------------------------------------------

def _data_dir():
    """Resolve the usage.db location. Mirrors ingest.py's resolver."""
    env = os.environ.get("CLAUDE_USAGE_DATA_DIR")
    if env:
        return os.path.expanduser(env)
    legacy = os.path.expanduser("~/.claude-usage")
    xdg = os.path.expanduser("~/.local/state/claude-usage")
    if os.path.exists(os.path.join(legacy, "usage.db")) and not os.path.exists(
        os.path.join(xdg, "usage.db")
    ):
        return legacy
    return xdg


DB_PATH: Final = os.path.join(_data_dir(), "usage.db")
LOCK_PATH: Final = os.path.join(_data_dir(), "ingest.lock")
PROGRESS_PATH: Final = os.path.join(_data_dir(), "ingest.progress")
SCHEDULE_PATH: Final = os.path.join(_data_dir(), "ingest.schedule.json")
INGEST_SCRIPT: Final = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ingest.py")

# --- Filters --------------------------------------------------------------


class RangePreset(StrEnum):
    """The date-range options. Values are both the button labels and what the
    URL and localStorage store, so renaming one drops saved selections."""
    TODAY = "Today"
    MONTH_TO_DATE = "MTD"
    LAST_7_DAYS = "7d"
    LAST_30_DAYS = "30d"
    LAST_90_DAYS = "90d"
    ALL = "All"
    CUSTOM = "Custom"


PRESET_DAYS: Final[Mapping[RangePreset, int]] = {
    RangePreset.LAST_7_DAYS: 7,
    RangePreset.LAST_30_DAYS: 30,
    RangePreset.LAST_90_DAYS: 90,
}
# Custom range to start from when there's no previous range to carry over.
DEFAULT_CUSTOM_DAYS: Final = 30
FILTER_PARAMS: Final = ("range", "account", "repo", "model", "from", "to")
FILTER_WIDGET_KEYS: Final = ("f_range", "f_accounts", "f_repos", "f_models", "f_custom")
MULTI_FILTER_PARAMS: Final = ("account", "repo", "model")
FILTER_PREFS_KEY: Final = "filter-prefs"

# --- Data -----------------------------------------------------------------

# Mirrors ingest.DEFAULT_ACCOUNT (the ~/.claude config dir).
DEFAULT_ACCOUNT: Final = "default"
# Mirrors ingest.SYNTHETIC_MODEL.
SYNTHETIC_MODEL: Final = "<synthetic>"
ATTRIBUTION_COLUMNS: Final = ("attribution_mcp_server", "attribution_mcp_tool", "attribution_skill")
# Mirrors ingest.CHARS_PER_TOKEN, which computes tool_calls.result_tokens_est.
CHARS_PER_TOKEN_EST: Final = 4
TOOL_COST_COLUMNS: Final = ("est_input_cost", "est_write_cost", "est_reread_cost", "est_cost", "rereads")

# --- Theme ----------------------------------------------------------------


class Theme(TypedDict):
    surface: str
    page: str
    ink_primary: str
    ink_secondary: str
    muted: str
    gridline: str
    border: str
    categorical: list[str]


LIGHT_THEME: Final[Theme] = Theme(
    surface="#ffffff",
    page="#ffffff",
    ink_primary="#08051f",
    ink_secondary="#5b5470",
    muted="#8b85a8",
    gridline="#e6e3f7",
    border="rgba(11,6,32,0.10)",
    categorical=["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#4a3aa7", "#e34948"],
)

# UI accent (buttons, focus rings, hero gradient) -- separate from the
# colorblind-validated categorical palette used for chart series.
ACCENT: Final = "#6f5cff"
ACCENT_DEEP: Final = "#4736c9"
ACCENT_INK: Final = "#160a70"
ACCENT_MAGENTA: Final = "#d14fff"
LAVENDER_PALE: Final = "#f3f2ff"
LAVENDER_MIST: Final = "#f5f3ff"
LAVENDER_TINT: Final = "#d6d4ff"
ACCENT_GRADIENT: Final = f"linear-gradient(90deg, {ACCENT}, {ACCENT_DEEP}, {ACCENT_INK})"

# Delta-chip colors: WCAG-legible foreground for text/border, plus a
# separate full-saturation variant used only for the soft outer glow.
SYNTH_PINK: Final = "#e6009c"
SYNTH_PINK_GLOW: Final = "#ff2ec4"
SYNTH_CYAN: Final = "#0089b3"
SYNTH_CYAN_GLOW: Final = "#00e5ff"
SYNTH_YELLOW: Final = "#a67c00"
SYNTH_YELLOW_GLOW: Final = "#f9f871"

DARK_THEME: Final[Theme] = Theme(
    surface="#1a1a19",
    page="#0d0d0d",
    ink_primary="#ffffff",
    ink_secondary="#c3c2b7",
    muted="#898781",
    gridline="#2c2c2a",
    border="rgba(255,255,255,0.10)",
    categorical=["#3987e5", "#d95926", "#199e70", "#c98500", "#d55181", "#008300", "#9085e9", "#e66767"],
)
# Sequential ramp for magnitude encodings (heatmap shading); never used as
# a categorical/identity color.
SEQUENTIAL_RAMP: Final = ["#cde2fb", "#9ec5f4", "#5598e7", "#2a78d6", "#184f95"]

STATUS_GOOD: Final = "#0ca30c"
STATUS_WARNING: Final = "#fab219"
STATUS_SERIOUS: Final = "#ec835a"
STATUS_CRITICAL: Final = "#d03b3b"

SEVERITY_COLOR: Final = {
    "good": STATUS_GOOD,
    "warning": STATUS_WARNING,
    "serious": STATUS_SERIOUS,
    "critical": STATUS_CRITICAL,
}
SEVERITY_ICON: Final = {"good": "✅", "warning": "⚠️", "serious": "🔴", "critical": "🔴"}

# --- Ask tab --------------------------------------------------------------

ASK_MODEL: Final = "claude-opus-5"
ASK_TIMEOUT_SECONDS: Final = 180
ASK_MCP_SERVER: Final = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ask_mcp_server.py")
# The MCP tool as Claude Code names it: mcp__<server name>__<tool name>.
ASK_CLI_TOOL: Final = "mcp__usage__run_sql"
CLI_AUTH_HINT: Final = "Run `claude auth login` in a terminal, then click **Re-check**."

# --- Ingest animation -----------------------------------------------------

INGEST_MESSAGES: Final = [
    "Scanning Claude Code transcripts\u2026",
    "Parsing token usage\u2026",
    "Pricing sessions against the rate card\u2026",
    "Resolving pull requests\u2026",
    "Assembling charts and trends\u2026",
]
