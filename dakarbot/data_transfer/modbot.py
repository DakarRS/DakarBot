"""Import data exported by ModBot or DakarBot."""
from __future__ import annotations

import time
from typing import TYPE_CHECKING, Any, Optional

import discord

from ..filtering import models as filtering_models
from ..filtering.models import AutoResponse, BadWord
from ..filtering.triggers import Trigger, TriggerType
from ..moderation import models as moderation_models
from ..moderation.models import Moderation, ModerationAction, Punishment, PunishmentAction
from . import ImportResult, parse_id

if TYPE_CHECKING:
    from ..bot import DakarBot
    from ..channel_settings import ChannelSettings
    from ..db import Database
    from ..guild_settings import GuildSettings

# Punishment-ladder actions. A ladder step can't be "strike", which would loop.
_VALID_PUNISHMENT_ACTIONS = {"ban", "kick", "mute", "softban"}


async def import_modbot_data(bot: "DakarBot", guild: discord.Guild, data: dict[str, Any]) -> ImportResult:
    await _import_guild_config(bot.guild_settings, guild, data.get("guildConfig") or {})

    channels = data.get("channels") or []
    await _import_channels(bot.guild_settings, bot.channel_settings, guild, channels)

    moderations = data.get("moderations") or []
    imported_moderations = await _import_moderations(bot.db, guild.id, moderations)

    responses = data.get("responses") or []
    imported_responses = await _import_auto_responses(bot.db, guild.id, responses)

    bad_words = data.get("badWords") or []
    imported_bad_words = await _import_bad_words(bot.db, guild.id, bad_words)

    return ImportResult(
        counts={
            "Channel Configs": len(channels),
            "Moderations": imported_moderations,
            "Responses": imported_responses,
            "Bad Words": imported_bad_words,
        }
    )


async def _import_guild_config(guild_settings: "GuildSettings", guild: discord.Guild, config: dict[str, Any]) -> None:
    for key, setter in (
        ("logChannel", guild_settings.set_log_channel_id),
        ("messageLogChannel", guild_settings.set_message_log_channel_id),
        ("joinLogChannel", guild_settings.set_join_log_channel_id),
    ):
        channel_id = parse_id(config.get(key))
        if channel_id is not None and guild.get_channel(channel_id) is None:
            channel_id = None
        await setter(guild.id, channel_id)

    muted_role_id = parse_id(config.get("mutedRole"))
    if muted_role_id is not None and guild.get_role(muted_role_id) is None:
        muted_role_id = None
    await guild_settings.set_muted_role_id(guild.id, muted_role_id)

    protected_ids = {
        role_id
        for raw_id in (config.get("protectedRoles") or [])
        if (role_id := parse_id(raw_id)) is not None and guild.get_role(role_id) is not None
    }
    await guild_settings.set_protected_role_ids(guild.id, protected_ids)

    if isinstance(config.get("invites"), bool):
        await guild_settings.set_invites_allowed(guild.id, config["invites"])
    if isinstance(config.get("linkCooldown"), (int, float)):
        await guild_settings.set_link_cooldown(guild.id, int(config["linkCooldown"]))
    if isinstance(config.get("attachmentCooldown"), (int, float)):
        await guild_settings.set_attachment_cooldown(guild.id, int(config["attachmentCooldown"]))
    if isinstance(config.get("caps"), bool):
        await guild_settings.set_caps_enabled(guild.id, config["caps"])
    if isinstance(config.get("antiSpam"), (int, float)):
        await guild_settings.set_anti_spam(guild.id, int(config["antiSpam"]))
    if isinstance(config.get("similarMessages"), (int, float)):
        await guild_settings.set_similar_messages(guild.id, int(config["similarMessages"]))

    for strikes_str, entry in (config.get("punishments") or {}).items():
        if not isinstance(entry, dict):
            continue
        try:
            strikes = int(strikes_str)
            action = PunishmentAction(entry.get("action"))
        except ValueError:
            continue
        if action.value not in _VALID_PUNISHMENT_ACTIONS:
            continue
        punishment = Punishment(action=action, duration=entry.get("duration"), count=entry.get("count"))
        await guild_settings.set_punishment(guild.id, strikes, punishment)


async def _import_channels(
    guild_settings: "GuildSettings", channel_settings: "ChannelSettings", guild: discord.Guild, channels: list[Any]
) -> None:
    for entry in channels:
        if not isinstance(entry, dict):
            continue
        channel_id = parse_id(entry.get("id"))
        if channel_id is None or guild.get_channel(channel_id) is None:
            continue
        invites = entry.get("invites")
        if isinstance(invites, bool):
            await guild_settings.set_channel_invites_override(guild.id, channel_id, invites)
        lock = entry.get("lock")
        if isinstance(lock, dict) and lock:
            await channel_settings.set_lock(guild.id, channel_id, lock)


async def _import_moderations(db: "Database", guild_id: int, moderations: list[Any]) -> int:
    count = 0
    for entry in moderations:
        if not isinstance(entry, dict):
            continue
        try:
            action = ModerationAction(entry.get("action"))
        except ValueError:
            continue
        user_id = parse_id(entry.get("userid"))
        if user_id is None:
            continue
        await moderation_models.create(
            db,
            Moderation(
                id=None,
                guild_id=guild_id,
                user_id=user_id,
                action=action,
                created=int(entry.get("created") or time.time()),
                value=int(entry.get("value") or 0),
                expire_time=parse_id(entry.get("expireTime")),
                reason=entry.get("reason") or "No reason provided.",
                comment=entry.get("comment"),
                moderator=parse_id(entry.get("moderator")),
                active=bool(entry.get("active", True)),
            ),
        )
        count += 1
    return count


def _import_trigger(raw: Any) -> Optional[Trigger]:
    if not isinstance(raw, dict):
        return None
    try:
        return Trigger(type=TriggerType(raw.get("type")), content=raw["content"], flags=raw.get("flags"))
    except (KeyError, ValueError):
        return None


def _import_channel_ids(raw: Any) -> list[int]:
    if not isinstance(raw, list):
        return []
    return [cid for c in raw if (cid := parse_id(c)) is not None]


async def _import_auto_responses(db: "Database", guild_id: int, responses: list[Any]) -> int:
    count = 0
    for entry in responses:
        if not isinstance(entry, dict):
            continue
        trigger = _import_trigger(entry.get("trigger"))
        if trigger is None:
            continue
        await filtering_models.create_auto_response(
            db,
            AutoResponse(
                id=None,
                guild_id=guild_id,
                trigger=trigger,
                response=entry.get("response") or "",
                is_global=bool(entry.get("global")),
                channel_ids=_import_channel_ids(entry.get("channels")),
            ),
        )
        count += 1
    return count


async def _import_bad_words(db: "Database", guild_id: int, bad_words: list[Any]) -> int:
    count = 0
    for entry in bad_words:
        if not isinstance(entry, dict):
            continue
        trigger = _import_trigger(entry.get("trigger"))
        if trigger is None:
            continue
        punishment_raw = entry.get("punishment") or {}
        try:
            action = PunishmentAction(punishment_raw.get("action", "none"))
        except ValueError:
            action = PunishmentAction.NONE
        punishment = Punishment(
            action=action, duration=punishment_raw.get("duration"), count=punishment_raw.get("count")
        )
        await filtering_models.create_bad_word(
            db,
            BadWord(
                id=None,
                guild_id=guild_id,
                trigger=trigger,
                punishment=punishment,
                response=entry.get("response") or "disabled",
                dm=entry.get("dm"),
                is_global=bool(entry.get("global")),
                channel_ids=_import_channel_ids(entry.get("channels")),
                priority=int(entry.get("priority") or 0),
            ),
        )
        count += 1
    return count
