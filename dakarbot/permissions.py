"""Checks shared by the commands and the dashboard: which roles may be handed out, and
which channels the bot can post in."""
from __future__ import annotations

from typing import Optional

import discord

# Handing these out would let anyone with enough coins or XP moderate or run the server.
UNSELLABLE_PERMISSIONS = discord.Permissions(
    administrator=True, manage_guild=True, manage_roles=True, manage_channels=True, manage_messages=True,
    manage_webhooks=True, ban_members=True, kick_members=True, moderate_members=True, mention_everyone=True,
)


def role_problem(role: discord.Role, author: Optional[discord.Member]) -> Optional[str]:
    """`author` is None for a bot owner giving support, who has no role of their own to compare."""
    if role.is_default() or role.managed:
        return "That role can't be given out."
    if role.permissions.value & UNSELLABLE_PERMISSIONS.value:
        return "That role has moderation or admin permissions, so it can't be given out."
    if role >= role.guild.me.top_role:
        return "That role is above mine, so I can't give it out. Move my role higher first."
    if author is not None and author != role.guild.owner and role >= author.top_role:
        return "You can only give out roles below your own highest role."
    return None


def can_post(channel: discord.abc.GuildChannel) -> bool:
    me = channel.guild.me
    if me is None:
        return False
    perms = channel.permissions_for(me)
    return perms.view_channel and perms.send_messages
