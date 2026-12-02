"""Import Vortex's temporary mutes, bans and strikes."""
from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any, Optional

import discord

from ..moderation import models as moderation_models
from ..moderation.models import Moderation, ModerationAction
from . import ImportResult, parse_id

if TYPE_CHECKING:
    from ..bot import DakarBot
    from ..db import Database

# Vortex marks permanent mutes and bans with JS's Number.MAX_SAFE_INTEGER instead of
# an expiry time.
_VORTEX_SENTINEL = 2**53 - 1


async def import_vortex_data(bot: "DakarBot", guild: discord.Guild, data: dict[str, Any]) -> ImportResult:
    moderator_id = bot.user.id if bot.user else None

    mute_count = await _import_vortex_timed(
        bot.db, guild.id, data.get("tempmutes") or {}, ModerationAction.MUTE, moderator_id
    )
    ban_count = await _import_vortex_timed(
        bot.db, guild.id, data.get("tempbans") or {}, ModerationAction.BAN, moderator_id
    )
    strike_count = await _import_vortex_strikes(bot.db, guild.id, data.get("strikes") or {}, moderator_id)

    return ImportResult(counts={"Mutes": mute_count, "Strikes": strike_count, "Bans": ban_count})


async def _import_vortex_timed(
    db: "Database", guild_id: int, entries: dict[str, Any], action: ModerationAction, moderator_id: Optional[int]
) -> int:
    count = 0
    for user_id_raw, value in entries.items():
        if not isinstance(value, (int, float)) or value >= _VORTEX_SENTINEL:
            continue
        user_id = parse_id(user_id_raw)
        if user_id is None:
            continue
        await moderation_models.create(
            db,
            Moderation(
                id=None,
                guild_id=guild_id,
                user_id=user_id,
                action=action,
                created=int(time.time()),
                expire_time=int(value),
                reason="Imported from Vortex",
                moderator=moderator_id,
            ),
        )
        count += 1
    return count


async def _import_vortex_strikes(
    db: "Database", guild_id: int, entries: dict[str, Any], moderator_id: Optional[int]
) -> int:
    count = 0
    for user_id_raw, value in entries.items():
        if not isinstance(value, (int, float)):
            continue
        user_id = parse_id(user_id_raw)
        if user_id is None:
            continue
        await moderation_models.create(
            db,
            Moderation(
                id=None,
                guild_id=guild_id,
                user_id=user_id,
                action=ModerationAction.STRIKE,
                created=int(time.time()),
                value=int(value),
                reason="Imported from Vortex",
                moderator=moderator_id,
            ),
        )
        count += 1
    return count
