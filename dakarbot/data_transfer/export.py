"""Export a server's data in ModBot's format."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..filtering import models as filtering_models
from ..filtering.triggers import Trigger
from . import DATA_TYPE

if TYPE_CHECKING:
    from ..bot import DakarBot
    from ..channel_settings import ChannelSettings
    from ..db import Database
    from ..guild_settings import GuildSettings


async def export_guild(bot: "DakarBot", guild_id: int) -> dict[str, Any]:
    return {
        "dataType": DATA_TYPE,
        "guildID": str(guild_id),
        "guildConfig": await _export_guild_config(bot.guild_settings, guild_id),
        "channels": await _export_channels(bot.guild_settings, bot.channel_settings, guild_id),
        "moderations": await _export_moderations(bot.db, guild_id),
        "responses": await _export_auto_responses(bot.db, guild_id),
        "badWords": await _export_bad_words(bot.db, guild_id),
    }


async def _export_guild_config(guild_settings: "GuildSettings", guild_id: int) -> dict[str, Any]:
    ladder = await guild_settings.get_punishment_ladder(guild_id)
    punishments = {
        str(strikes): {"action": p.action.value, "duration": p.duration, "count": p.count}
        for strikes, p in ladder.items()
    }
    muted_role_id = await guild_settings.get_muted_role_id(guild_id)
    log_channel_id = await guild_settings.get_log_channel_id(guild_id)
    message_log_channel_id = await guild_settings.get_message_log_channel_id(guild_id)
    join_log_channel_id = await guild_settings.get_join_log_channel_id(guild_id)

    return {
        "logChannel": str(log_channel_id) if log_channel_id else None,
        "messageLogChannel": str(message_log_channel_id) if message_log_channel_id else None,
        "joinLogChannel": str(join_log_channel_id) if join_log_channel_id else None,
        "mutedRole": str(muted_role_id) if muted_role_id else None,
        "playlist": None,
        "helpcenter": None,
        "invites": await guild_settings.get_invites_allowed(guild_id),
        "linkCooldown": await guild_settings.get_link_cooldown(guild_id),
        "attachmentCooldown": await guild_settings.get_attachment_cooldown(guild_id),
        "caps": await guild_settings.get_caps_enabled(guild_id),
        "antiSpam": await guild_settings.get_anti_spam(guild_id),
        "similarMessages": await guild_settings.get_similar_messages(guild_id),
        "safeSearch": {"enabled": False, "strikes": 0, "likelihood": 1},
        "protectedRoles": [str(r) for r in await guild_settings.get_protected_role_ids(guild_id)],
        "punishments": punishments,
    }


async def _export_channels(
    guild_settings: "GuildSettings", channel_settings: "ChannelSettings", guild_id: int
) -> list[dict[str, Any]]:
    overrides = await guild_settings.get_all_channel_invite_overrides(guild_id)
    locked_ids = set(await channel_settings.get_locked_channel_ids(guild_id))
    channel_ids = set(overrides) | locked_ids

    result = []
    for channel_id in sorted(channel_ids):
        lock = await channel_settings.get_lock(channel_id) if channel_id in locked_ids else {}
        result.append({"id": str(channel_id), "invites": overrides.get(channel_id), "lock": lock})
    return result


async def _export_moderations(db: "Database", guild_id: int) -> list[dict[str, Any]]:
    rows = await db.fetchall("SELECT * FROM moderations WHERE guild_id = $1", guild_id)
    return [
        {
            "id": row["id"],
            "guildid": str(row["guild_id"]),
            "userid": str(row["user_id"]),
            "action": row["action"],
            "created": row["created"],
            "value": row["value"],
            "reason": row["reason"],
            "comment": row["comment"],
            "expireTime": row["expire_time"],
            "moderator": str(row["moderator"]) if row["moderator"] else None,
            "active": row["active"],
        }
        for row in rows
    ]


def _export_trigger(trigger: Trigger) -> dict[str, Any]:
    return {"type": trigger.type.value, "content": trigger.content, "flags": trigger.flags}


async def _export_auto_responses(db: "Database", guild_id: int) -> list[dict[str, Any]]:
    responses = await filtering_models.get_all_auto_responses(db, guild_id)
    return [
        {
            "id": r.id,
            "trigger": _export_trigger(r.trigger),
            "response": r.response,
            "global": r.is_global,
            "channels": [str(c) for c in r.channel_ids],
        }
        for r in responses
    ]


async def _export_bad_words(db: "Database", guild_id: int) -> list[dict[str, Any]]:
    words = await filtering_models.get_all_bad_words(db, guild_id)
    return [
        {
            "id": w.id,
            "trigger": _export_trigger(w.trigger),
            "response": w.response,
            "global": w.is_global,
            "channels": [str(c) for c in w.channel_ids],
            "punishment": {
                "action": w.punishment.action.value,
                "duration": w.punishment.duration,
                "count": w.punishment.count,
            },
            "priority": w.priority,
            "dm": w.dm,
        }
        for w in words
    ]
