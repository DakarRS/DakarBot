"""Who may manage a server from the dashboard: members with Manage Server, in servers
the bot is in. Anything else is a 404, so server ids can't be probed."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Optional

import discord
from fastapi import Depends

from .auth import CurrentUser
from .deps import Bot, bad_request, not_found


def can_manage(member: Optional[discord.Member]) -> bool:
    return member is not None and member.guild_permissions.manage_guild


@dataclass(frozen=True)
class Managed:
    guild: discord.Guild
    member: discord.Member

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


async def managed_guild(guild_id: int, user: CurrentUser, bot: Bot) -> Managed:
    guild = bot.get_guild(guild_id)
    member = None
    if guild is not None:
        member = guild.get_member(user.id)
        if member is None:
            try:
                member = await guild.fetch_member(user.id)
            except discord.HTTPException:
                member = None
    if not can_manage(member):
        raise not_found("Server not found.")
    return Managed(guild, member)


ManagedGuild = Annotated[Managed, Depends(managed_guild)]
