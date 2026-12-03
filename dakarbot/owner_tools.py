"""Owner actions shared by /owner and the dashboard."""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import discord

from .blacklist import BlacklistKind

if TYPE_CHECKING:
    from .bot import DakarBot


class OwnerActionError(ValueError):
    """Raised with a message that's safe to show the owner."""


async def blacklist_target(
    bot: "DakarBot", kind: BlacklistKind, target_id: int, reason: Optional[str]
) -> Optional[discord.Guild]:
    """Blacklists a user or server. Leaves the server if the bot is in it, and returns it."""
    if kind is BlacklistKind.USER and target_id in bot.owner_ids:
        raise OwnerActionError("You can't blacklist a bot owner.")
    guild = bot.get_guild(target_id) if kind is BlacklistKind.SERVER else None
    target = guild if kind is BlacklistKind.SERVER else await _try_find_user(bot, target_id)
    if not await bot.blacklist.add(kind, target_id, reason, target.name if target else None):
        raise OwnerActionError(f"That {kind.value} is already blacklisted.")
    if guild is not None:
        await guild.leave()
    return guild


async def _try_find_user(bot: "DakarBot", user_id: int) -> Optional[discord.User]:
    """A failed lookup shouldn't stop someone from being blacklisted."""
    try:
        return await find_user(bot, user_id)
    except discord.HTTPException:
        return None


async def find_user(bot: "DakarBot", user_id: int) -> Optional[discord.User]:
    try:
        return await bot.get_or_fetch_user(user_id)
    except discord.NotFound:
        return None


def mutual_servers(bot: "DakarBot", user_id: int) -> list[discord.Guild]:
    return [g for g in bot.guilds if g.get_member(user_id)]
