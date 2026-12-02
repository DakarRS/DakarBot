"""Who may manage a server from the dashboard: members with Manage Server, in servers
the bot is in, and bot owners for support. Anything else is a 404, so server ids can't be probed."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Annotated, Optional

import discord
from fastapi import Depends, Request

from .auth import CurrentUser
from .deps import Bot, bad_request, not_found

logger = logging.getLogger("dakarbot.api")


def can_manage(member: Optional[discord.Member]) -> bool:
    return member is not None and member.guild_permissions.manage_guild


@dataclass(frozen=True)
class Managed:
    guild: discord.Guild
    member: Optional[discord.Member]  # None for a bot owner giving support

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


async def managed_guild(guild_id: int, request: Request, user: CurrentUser, bot: Bot) -> Managed:
    guild = bot.get_guild(guild_id)
    member = None
    if guild is not None:
        member = guild.get_member(user.id)
        if member is None:
            try:
                member = await guild.fetch_member(user.id)
            except discord.HTTPException:
                member = None
    if can_manage(member):
        return Managed(guild, member)
    if guild is None or not await bot.is_owner(user):
        raise not_found("Server not found.")
    if request.method != "GET":
        logger.info("Support access: owner %s, %s %s", user.id, request.method, request.url.path)
    return Managed(guild, None)


ManagedGuild = Annotated[Managed, Depends(managed_guild)]
