"""Bad words and auto-responses: chat filters stored per guild, applying to every
channel or to chosen ones. Image scanning isn't supported.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Optional

from ..db import Database
from ..moderation.models import Punishment, PunishmentAction
from .triggers import FilterError, Trigger, TriggerType, parse_trigger, trigger_matches

CACHE_TTL = 10 * 60

DEFAULT_BAD_WORD_RESPONSE = "Your message includes words/phrases that are not allowed here!"


@dataclass
class _CacheEntry:
    items: list[Any]
    expires_at: float


class _GuildCache:
    """Each guild's whole list, filtered by channel in memory."""

    def __init__(self) -> None:
        self._cache: dict[int, _CacheEntry] = {}

    def get(self, guild_id: int) -> Optional[list[Any]]:
        entry = self._cache.get(guild_id)
        if entry is None or entry.expires_at <= time.monotonic():
            return None
        return entry.items

    def set(self, guild_id: int, items: list[Any]) -> None:
        self._cache[guild_id] = _CacheEntry(items=items, expires_at=time.monotonic() + CACHE_TTL)

    def invalidate(self, guild_id: int) -> None:
        self._cache.pop(guild_id, None)


class _ChatFilter:
    """Shared by bad words and auto-responses: a trigger, scoped globally or to channels."""

    trigger: Trigger
    is_global: bool
    channel_ids: list[int]

    def matches(self, content: str) -> bool:
        return trigger_matches(self.trigger, content)

    def applies_to_channel(self, channel_id: int) -> bool:
        return self.is_global or channel_id in self.channel_ids


NO_SCOPE_ERROR = "Make it global or pick a channel."


def edit_trigger(item: _ChatFilter, trigger_type: Optional[str], content: Optional[str]) -> None:
    """Changes the trigger; either part left as None keeps its current value."""
    if trigger_type is None and content is None:
        return
    current = item.trigger
    # as_content_string keeps a regex in its /pattern/flags form, which parse_trigger expects.
    item.trigger = parse_trigger(
        trigger_type or current.type.value, content if content is not None else current.as_content_string()
    )


def set_scope(item: _ChatFilter, is_global: Optional[bool], channel_ids: Optional[list[int]]) -> None:
    """Applies whichever of the two is given, then requires some scope."""
    if is_global is not None:
        item.is_global = is_global
    if channel_ids is not None:
        item.channel_ids = channel_ids
    if not item.is_global and not item.channel_ids:
        raise FilterError(NO_SCOPE_ERROR)


_BAD_WORD_COLUMNS = (
    "id, guild_id, trigger_type, trigger_content, trigger_flags, punishment_action,"
    " punishment_duration, punishment_count, response, dm, is_global, channel_ids, priority"
)

_bad_word_cache = _GuildCache()


@dataclass
class BadWord(_ChatFilter):
    id: Optional[int]
    guild_id: int
    trigger: Trigger
    punishment: Punishment
    response: str
    dm: Optional[str]
    is_global: bool
    channel_ids: list[int]
    priority: int

    @classmethod
    def _from_row(cls, row: dict[str, Any]) -> "BadWord":
        return cls(
            id=row["id"],
            guild_id=row["guild_id"],
            trigger=Trigger(TriggerType(row["trigger_type"]), row["trigger_content"], row["trigger_flags"]),
            punishment=Punishment(
                action=PunishmentAction(row["punishment_action"]),
                duration=row["punishment_duration"],
                count=row["punishment_count"],
            ),
            response=row["response"],
            dm=row["dm"],
            is_global=row["is_global"],
            channel_ids=list(row["channel_ids"]),
            priority=row["priority"],
        )

    def get_response(self) -> Optional[str]:
        if self.response == "disabled":
            return None
        return DEFAULT_BAD_WORD_RESPONSE if self.response == "default" else self.response


async def create_bad_word(db: Database, bad_word: BadWord) -> BadWord:
    new_id = await db.insert(
        """
        INSERT INTO bad_words
            (guild_id, trigger_type, trigger_content, trigger_flags, punishment_action,
             punishment_duration, punishment_count, response, dm, is_global, channel_ids, priority)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
        RETURNING id
        """,
        bad_word.guild_id,
        bad_word.trigger.type.value,
        bad_word.trigger.content,
        bad_word.trigger.flags,
        bad_word.punishment.action.value,
        bad_word.punishment.duration,
        bad_word.punishment.count,
        bad_word.response,
        bad_word.dm,
        bad_word.is_global,
        bad_word.channel_ids,
        bad_word.priority,
    )
    bad_word.id = new_id
    _bad_word_cache.invalidate(bad_word.guild_id)
    return bad_word


async def update_bad_word(db: Database, bad_word: BadWord) -> None:
    await db.execute(
        """
        UPDATE bad_words SET
            trigger_type = $1, trigger_content = $2, trigger_flags = $3, punishment_action = $4,
            punishment_duration = $5, punishment_count = $6, response = $7, dm = $8,
            is_global = $9, channel_ids = $10, priority = $11
        WHERE id = $12
        """,
        bad_word.trigger.type.value,
        bad_word.trigger.content,
        bad_word.trigger.flags,
        bad_word.punishment.action.value,
        bad_word.punishment.duration,
        bad_word.punishment.count,
        bad_word.response,
        bad_word.dm,
        bad_word.is_global,
        bad_word.channel_ids,
        bad_word.priority,
        bad_word.id,
    )
    _bad_word_cache.invalidate(bad_word.guild_id)


async def get_bad_word(db: Database, guild_id: int, bad_word_id: int) -> Optional[BadWord]:
    row = await db.fetchone(
        f"SELECT {_BAD_WORD_COLUMNS} FROM bad_words WHERE guild_id = $1 AND id = $2", guild_id, bad_word_id
    )
    return BadWord._from_row(row) if row else None


async def delete_bad_word(db: Database, guild_id: int, bad_word_id: int) -> None:
    await db.execute("DELETE FROM bad_words WHERE guild_id = $1 AND id = $2", guild_id, bad_word_id)
    _bad_word_cache.invalidate(guild_id)


async def get_all_bad_words(db: Database, guild_id: int) -> list[BadWord]:
    cached = _bad_word_cache.get(guild_id)
    if cached is not None:
        return cached
    rows = await db.fetchall(
        f"SELECT {_BAD_WORD_COLUMNS} FROM bad_words WHERE guild_id = $1 ORDER BY id", guild_id
    )
    items = [BadWord._from_row(row) for row in rows]
    _bad_word_cache.set(guild_id, items)
    return items


async def get_bad_words_for_channel(db: Database, guild_id: int, channel_id: int) -> list[BadWord]:
    """Global bad-words plus this channel's, highest priority first."""
    all_words = await get_all_bad_words(db, guild_id)
    applicable = [w for w in all_words if w.applies_to_channel(channel_id)]
    applicable.sort(key=lambda w: w.priority, reverse=True)
    return applicable


_AUTO_RESPONSE_COLUMNS = "id, guild_id, trigger_type, trigger_content, trigger_flags, response, is_global, channel_ids"

_auto_response_cache = _GuildCache()


@dataclass
class AutoResponse(_ChatFilter):
    id: Optional[int]
    guild_id: int
    trigger: Trigger
    response: str
    is_global: bool
    channel_ids: list[int]

    @classmethod
    def _from_row(cls, row: dict[str, Any]) -> "AutoResponse":
        return cls(
            id=row["id"],
            guild_id=row["guild_id"],
            trigger=Trigger(TriggerType(row["trigger_type"]), row["trigger_content"], row["trigger_flags"]),
            response=row["response"],
            is_global=row["is_global"],
            channel_ids=list(row["channel_ids"]),
        )


async def create_auto_response(db: Database, response: AutoResponse) -> AutoResponse:
    new_id = await db.insert(
        """
        INSERT INTO auto_responses (guild_id, trigger_type, trigger_content, trigger_flags, response, is_global, channel_ids)
        VALUES ($1, $2, $3, $4, $5, $6, $7)
        RETURNING id
        """,
        response.guild_id,
        response.trigger.type.value,
        response.trigger.content,
        response.trigger.flags,
        response.response,
        response.is_global,
        response.channel_ids,
    )
    response.id = new_id
    _auto_response_cache.invalidate(response.guild_id)
    return response


async def update_auto_response(db: Database, response: AutoResponse) -> None:
    await db.execute(
        """
        UPDATE auto_responses SET
            trigger_type = $1, trigger_content = $2, trigger_flags = $3, response = $4,
            is_global = $5, channel_ids = $6
        WHERE id = $7
        """,
        response.trigger.type.value,
        response.trigger.content,
        response.trigger.flags,
        response.response,
        response.is_global,
        response.channel_ids,
        response.id,
    )
    _auto_response_cache.invalidate(response.guild_id)


async def get_auto_response(db: Database, guild_id: int, response_id: int) -> Optional[AutoResponse]:
    row = await db.fetchone(
        f"SELECT {_AUTO_RESPONSE_COLUMNS} FROM auto_responses WHERE guild_id = $1 AND id = $2",
        guild_id,
        response_id,
    )
    return AutoResponse._from_row(row) if row else None


async def delete_auto_response(db: Database, guild_id: int, response_id: int) -> None:
    await db.execute("DELETE FROM auto_responses WHERE guild_id = $1 AND id = $2", guild_id, response_id)
    _auto_response_cache.invalidate(guild_id)


async def get_all_auto_responses(db: Database, guild_id: int) -> list[AutoResponse]:
    cached = _auto_response_cache.get(guild_id)
    if cached is not None:
        return cached
    rows = await db.fetchall(
        f"SELECT {_AUTO_RESPONSE_COLUMNS} FROM auto_responses WHERE guild_id = $1 ORDER BY id", guild_id
    )
    items = [AutoResponse._from_row(row) for row in rows]
    _auto_response_cache.set(guild_id, items)
    return items


async def get_auto_responses_for_channel(db: Database, guild_id: int, channel_id: int) -> list[AutoResponse]:
    all_responses = await get_all_auto_responses(db, guild_id)
    return [r for r in all_responses if r.applies_to_channel(channel_id)]
