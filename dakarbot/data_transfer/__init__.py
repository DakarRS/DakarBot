"""Server data export and import, in ModBot's "modbot-1.x" JSON format, plus Vortex
imports. Using ModBot's format means a server can move between the two bots either way.

Fields DakarBot has no setting for (playlist, helpcenter, safeSearch) are exported
with inert defaults and ignored on import. Imported rows always get new ids, so they
can't collide with existing ones.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

DATA_TYPE = "modbot-1.0.0"


def parse_id(value: Any) -> Optional[int]:
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def detect_format(data: Any) -> Optional[str]:
    """"modbot", "vortex", or None if the format isn't recognized."""
    if not isinstance(data, dict):
        return None
    data_type = data.get("dataType")
    if not data_type:
        if all(key in data for key in ("tempmutes", "strikes", "tempbans")):
            return "vortex"
        return None
    if isinstance(data_type, str) and data_type.lower().startswith("modbot-1."):
        return "modbot"
    return None


@dataclass
class ImportResult:
    counts: dict[str, int] = field(default_factory=dict)


# Imported last: these modules use the helpers above.
from .export import export_guild  # noqa: E402
from .modbot import import_modbot_data  # noqa: E402
from .vortex import import_vortex_data  # noqa: E402

__all__ = ["DATA_TYPE", "ImportResult", "detect_format", "export_guild", "import_modbot_data",
           "import_vortex_data", "parse_id"]
