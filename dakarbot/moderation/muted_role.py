"""Switching the muted role: deny it speaking everywhere and move active mutes onto it."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

import discord

from ..db import Database
from . import models
from .models import ModerationAction

if TYPE_CHECKING:
    from ..guild_settings import GuildSettings  # imports models, so only for hints

logger = logging.getLogger("dakarbot.moderation")

DENIED_PERMISSIONS = (
    "send_messages",
    "add_reactions",
    "speak",
    "send_messages_in_threads",
    "create_public_threads",
)


class MutedRoleError(Exception):
    pass


def role_is_editable(guild: discord.Guild, role: discord.Role) -> bool:
    me = guild.me
    return (
        me is not None
        and me.guild_permissions.manage_roles
        and me.top_role > role
        and not role.managed
        and role != guild.default_role
    )


def check_can_apply(guild: discord.Guild, role: discord.Role, old_role: discord.Role | None) -> None:
    """Raises MutedRoleError before anything changes if the switch can't be done."""
    if not role_is_editable(guild, role):
        raise MutedRoleError("I can't manage that role. Check my role position and permissions.")
    if old_role is not None and old_role != role and not role_is_editable(guild, old_role):
        raise MutedRoleError(f"I can't manage the current muted role ({old_role.mention}) to move members off it.")


async def apply(db: Database, guild_settings: GuildSettings, guild: discord.Guild, role: discord.Role) -> None:
    old_id = await guild_settings.get_muted_role_id(guild.id)
    old_role = guild.get_role(old_id) if old_id else None
    check_can_apply(guild, role, old_role)

    for channel in guild.channels:
        if not channel.permissions_for(guild.me).manage_roles:
            continue
        overwrite = channel.overwrites_for(role)
        if all(getattr(overwrite, perm) is False for perm in DENIED_PERMISSIONS):
            continue
        for perm in DENIED_PERMISSIONS:
            setattr(overwrite, perm, False)
        try:
            await channel.set_permissions(role, overwrite=overwrite, reason="Muted role setup")
        except discord.HTTPException:
            logger.exception("Failed to set muted-role overwrite in channel %s", channel.id)

    if old_role is not None and old_role != role:
        for record in await models.get_all_active(db, guild.id, ModerationAction.MUTE):
            member = guild.get_member(record.user_id)
            if member is None:
                continue
            try:
                if old_role in member.roles:
                    await member.remove_roles(old_role, reason="Muted role changed")
                await member.add_roles(role, reason="Muted role changed")
            except discord.HTTPException:
                logger.exception("Failed to move member %s to the new muted role", member.id)

    await guild_settings.set_muted_role_id(guild.id, role.id)
