"""In-memory automod state: recent messages for spam and similar-message detection,
and link/attachment cooldowns. A restart clears it.

Cooldowns store when they end, so cleanup never drops one that's still running.
"""
from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field

import discord

from ..bot import DakarBot
from .triggers import compare_two_strings

# How long a message counts toward spam and similar-message checks.
MESSAGE_RETENTION_SECONDS = 60

# How similar two messages must be (0 to 1) to count as the same.
SIMILARITY_THRESHOLD = 0.85


# ---- spam / similar-message tracking ----


@dataclass
class _TrackedMessage:
    message: discord.Message
    added_at: float


@dataclass
class _UserTracker:
    entries: list[_TrackedMessage] = field(default_factory=list)
    warned: bool = False


_spam_trackers: dict[str, _UserTracker] = {}


def _spam_key(guild_id: int, user_id: int) -> str:
    return f"{guild_id}-{user_id}"


def _prune(tracker: _UserTracker, now: float) -> None:
    while tracker.entries and now - tracker.entries[0].added_at >= MESSAGE_RETENTION_SECONDS:
        tracker.entries.pop(0)


def add_message(message: discord.Message) -> None:
    """Call before check_spam/check_similar: both count the message itself."""
    key = _spam_key(message.guild.id, message.author.id)
    now = time.monotonic()
    tracker = _spam_trackers.setdefault(key, _UserTracker())
    _prune(tracker, now)
    tracker.entries.append(_TrackedMessage(message=message, added_at=now))


def _similar_enough(a: discord.Message, b: discord.Message) -> bool:
    return compare_two_strings(a.content, b.content) > SIMILARITY_THRESHOLD


async def _bulk_delete(bot: DakarBot, messages: list[discord.Message], reason: str) -> None:
    if not messages:
        return
    bot.recently_deleted_message_ids.update(m.id for m in messages)
    try:
        await messages[0].channel.delete_messages(messages)
    except discord.HTTPException:
        pass
    # A bulk delete bypasses bot.delete_message, so log each message's reason here.
    for m in messages:
        bot.dispatch("automod_delete", m, reason)


async def check_spam(bot: DakarBot, message: discord.Message, limit: int, timeout_seconds: float) -> bool:
    """Deletes the user's recent messages if there are more than `limit`, warning once
    per window. Returns whether anything was deleted."""
    key = _spam_key(message.guild.id, message.author.id)
    tracker = _spam_trackers.get(key)
    if tracker is None or len(tracker.entries) <= limit:
        return False

    await _bulk_delete(bot, [entry.message for entry in tracker.entries], "Sending messages too quickly")
    if not tracker.warned:
        tracker.warned = True
        await send_warning(bot, message, "You're sending messages too fast, slow down!", timeout_seconds)
    return True


async def check_similar(bot: DakarBot, message: discord.Message, limit: int, timeout_seconds: float) -> bool:
    """Deletes every message in the tracking window that's similar enough to this one
    if that count exceeds `limit`, warning once per tracking window."""
    key = _spam_key(message.guild.id, message.author.id)
    tracker = _spam_trackers.get(key)
    if tracker is None:
        return False

    similar = [entry.message for entry in tracker.entries if _similar_enough(message, entry.message)]
    if len(similar) <= limit:
        return False

    await _bulk_delete(bot, similar, "Repeating messages")
    if not tracker.warned:
        tracker.warned = True
        await send_warning(bot, message, "Please stop sending the same message!", timeout_seconds)
    return True


async def send_warning(bot: DakarBot, message: discord.Message, text: str, timeout_seconds: float) -> None:
    """Posts a warning mentioning the author, deleted again after `timeout_seconds`."""
    try:
        response = await message.channel.send(f"{message.author.mention} {text}")
    except discord.HTTPException:
        return
    bot.loop.create_task(_delayed_delete(bot, response, timeout_seconds))


async def _delayed_delete(bot: DakarBot, message: discord.Message, delay: float) -> None:
    await asyncio.sleep(delay)
    try:
        await bot.delete_message(message)
    except discord.HTTPException:
        pass


# ---- link / attachment cooldowns ----

_cooldown_ends: dict[str, int] = {}


def _cooldown_key(kind: str, guild_id: int, user_id: int) -> str:
    return f"{kind}-{guild_id}-{user_id}"


def check_cooldown(kind: str, guild_id: int, user_id: int, cooldown_seconds: int) -> "int | None":
    """None if allowed (starting a new cooldown), else the seconds left."""
    key = _cooldown_key(kind, guild_id, user_id)
    now = int(time.time())
    cooldown_end = _cooldown_ends.get(key, 0)
    if cooldown_end <= now:
        _cooldown_ends[key] = now + cooldown_seconds
        return None
    return cooldown_end - now


def cleanup_stale() -> None:
    """Drops expired entries so memory stays bounded. Run periodically."""
    now_ts = int(time.time())
    stale_cooldowns = [k for k, end in _cooldown_ends.items() if end <= now_ts]
    for key in stale_cooldowns:
        del _cooldown_ends[key]

    now_mono = time.monotonic()
    empty_trackers = []
    for key, tracker in _spam_trackers.items():
        _prune(tracker, now_mono)
        if not tracker.entries:
            empty_trackers.append(key)
    for key in empty_trackers:
        del _spam_trackers[key]
