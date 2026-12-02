"""Who may use which part of a server's dashboard. Changing a part needs the same permission
as the command it mirrors; anyone who can change one part can view the rest. Bot owners can
open everything for support. Anyone else gets a 404, so server ids can't be probed."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Annotated, Any, Awaitable, Callable, Optional

import discord
from fastapi import Depends, HTTPException, Request

from .auth import CurrentUser
from .deps import Bot, bad_request, not_found

logger = logging.getLogger("dakarbot.api")


AREAS = ("settings", "bad-word", "auto-response", "levels-admin", "shop-admin", "moderation")


def allowed_areas(bot: Any, member: Optional[discord.Member]) -> list[str]:
    """The commands in AREAS this member has the permissions for. A command that isn't
    loaded, or that everyone can use, opens nothing."""
    if member is None:
        return []
    required = {
        c.name: c.default_member_permissions for c in bot.pending_application_commands if c.name in AREAS
    }
    return [a for a in AREAS if (perms := required.get(a)) and perms.value and member.guild_permissions >= perms]


@dataclass(frozen=True)
class Managed:
    guild: discord.Guild
    member: Optional[discord.Member]  # None for a bot owner giving support
    areas: list[str]  # What they can change

    def text_channel(self, channel_id: int) -> discord.TextChannel:
        channel = self.guild.get_channel(channel_id)
        if not isinstance(channel, discord.TextChannel):
            raise bad_request("That channel doesn't exist.")
        return channel

    def role(self, role_id: int) -> discord.Role:
        role = self.guild.get_role(role_id)
        if role is None:
            raise bad_request("That role doesn't exist.")
        return role


async def _managed(guild_id: int, request: Request, user: CurrentUser, bot: Any, area: Optional[str]) -> Managed:
    guild = bot.get_guild(guild_id)
    if guild is None:
        raise not_found("Server not found.")
    member = guild.get_member(user.id)
    if member is None:
        try:
            member = await guild.fetch_member(user.id)
        except discord.HTTPException:
            member = None
    areas = allowed_areas(bot, member)
    if await bot.is_owner(user):
        if area in areas or len(areas) == len(AREAS):
            return Managed(guild, member, list(AREAS))
        if request.method != "GET":
            logger.info("Support access: owner %s, %s %s", user.id, request.method, request.url.path)
        return Managed(guild, None, list(AREAS))
    if not areas:
        raise not_found("Server not found.")
    if request.method != "GET" and area not in areas:
        raise HTTPException(403, "You don't have permission to change this.")
    return Managed(guild, member, areas)


def managed_by(area: Optional[str]) -> Callable[..., Awaitable[Managed]]:
    """A dependency for routes that mirror `area`'s command, or with None, any of them."""
    async def dependency(guild_id: int, request: Request, user: CurrentUser, bot: Bot) -> Managed:
        return await _managed(guild_id, request, user, bot, area)

    return dependency


AnyArea = Annotated[Managed, Depends(managed_by(None))]
SettingsArea = Annotated[Managed, Depends(managed_by("settings"))]
BadWordArea = Annotated[Managed, Depends(managed_by("bad-word"))]
AutoResponseArea = Annotated[Managed, Depends(managed_by("auto-response"))]
LevelsArea = Annotated[Managed, Depends(managed_by("levels-admin"))]
ShopArea = Annotated[Managed, Depends(managed_by("shop-admin"))]
CasesArea = Annotated[Managed, Depends(managed_by("moderation"))]
