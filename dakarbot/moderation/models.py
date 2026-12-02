"""Moderation cases: the types, the strike punishment ladder and the database queries.
ModeratedMember (member.py) performs actions; display.py formats cases for Discord.
"""
from __future__ import annotations

import json
import time
from dataclasses import dataclass
from enum import Enum
from typing import Any, Optional, Union

import discord

from ..db import Database

# A live member, or just a user (e.g. a banned account that left).
ModerationTarget = Union[discord.Member, discord.User]

# Action types that count as a "duplicate moderation" trigger for the confirmation
# prompt. unban/unmute/pardon deliberately don't count.
DUPLICATE_TRIGGER_ACTIONS = ("kick", "ban", "mute", "strike", "softban")

# Trigger window for the duplicate-moderation confirmation prompt.
MODERATION_WARN_DURATION = 5 * 60

# How long a pending confirmation button stays valid.
CONFIRMATION_DURATION = 15 * 60

# Discord's own timeout ceiling; longer mutes must use a muted role instead.
TIMEOUT_LIMIT = 28 * 24 * 3600

# Discord's own limit on how far back a ban can purge messages.
BAN_MESSAGE_DELETE_LIMIT = 7 * 24 * 3600

# Default message-history window for /ban and /soft-ban when no `delete` option given.
DEFAULT_DELETE_MESSAGE_SECONDS = 3600

MODERATIONS_PER_PAGE = 20


class ModerationAction(str, Enum):
    BAN = "ban"
    UNBAN = "unban"
    KICK = "kick"
    MUTE = "mute"
    UNMUTE = "unmute"
    SOFTBAN = "softban"
    STRIKE = "strike"
    PARDON = "pardon"


@dataclass
class Moderation:
    id: Optional[int]
    guild_id: int
    user_id: int
    action: ModerationAction
    created: int
    value: int = 0
    expire_time: Optional[int] = None
    reason: str = "No reason provided."
    comment: Optional[str] = None
    moderator: Optional[int] = None
    active: bool = True

    @property
    def duration(self) -> Optional[int]:
        if self.expire_time is None:
            return None
        return self.expire_time - self.created

    @classmethod
    def _from_row(cls, row: dict[str, Any]) -> "Moderation":
        return cls(
            id=row["id"],
            guild_id=row["guild_id"],
            user_id=row["user_id"],
            action=ModerationAction(row["action"]),
            created=row["created"],
            value=row["value"],
            expire_time=row["expire_time"],
            reason=row["reason"] or "No reason provided.",
            comment=row["comment"],
            moderator=row["moderator"],
            active=bool(row["active"]),
        )


class PunishmentAction(str, Enum):
    NONE = "none"
    STRIKE = "strike"
    MUTE = "mute"
    SOFTBAN = "softban"
    BAN = "ban"
    KICK = "kick"


@dataclass
class Punishment:
    action: PunishmentAction
    duration: Optional[int] = None
    count: Optional[int] = None


# Keyed by strike count. Counts without an entry fall back to the one below.
DEFAULT_LADDER: dict[int, Punishment] = {
    1: Punishment(PunishmentAction.MUTE, duration=5 * 60),
    2: Punishment(PunishmentAction.MUTE, duration=30 * 60),
    3: Punishment(PunishmentAction.MUTE, duration=3 * 3600),
    5: Punishment(PunishmentAction.BAN, duration=1 * 24 * 3600),
    6: Punishment(PunishmentAction.BAN, duration=7 * 24 * 3600),
    7: Punishment(PunishmentAction.BAN, duration=14 * 24 * 3600),
    8: Punishment(PunishmentAction.BAN, duration=60 * 24 * 3600),
    9: Punishment(PunishmentAction.BAN, duration=180 * 24 * 3600),
    11: Punishment(PunishmentAction.BAN, duration=None),
}


def find_punishment(ladder: dict[int, Punishment], strikes: int) -> Optional[Punishment]:
    """The punishment at the nearest threshold at or below `strikes`. Reaching 4 with
    no entry for 4 repeats the punishment for 3."""
    while strikes > 0:
        punishment = ladder.get(strikes)
        if punishment:
            return punishment
        strikes -= 1
    return None


async def create(db: Database, moderation: Moderation) -> Moderation:
    # A new case supersedes the user's active case of the same type.
    await disable_active(db, moderation.guild_id, moderation.user_id, moderation.action)
    new_id = await db.insert(
        """
        INSERT INTO moderations
            (guild_id, user_id, action, created, value, expire_time, reason, comment, moderator, active)
        VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10)
        RETURNING id
        """,
        moderation.guild_id,
        moderation.user_id,
        moderation.action.value,
        moderation.created,
        moderation.value,
        moderation.expire_time,
        moderation.reason,
        moderation.comment,
        moderation.moderator,
        moderation.active,
    )
    moderation.id = new_id
    return moderation


async def disable_active(db: Database, guild_id: int, user_id: int, action: ModerationAction) -> None:
    await db.execute(
        "UPDATE moderations SET active = FALSE"
        " WHERE active = TRUE AND guild_id = $1 AND user_id = $2 AND action = $3",
        guild_id,
        user_id,
        action.value,
    )


async def get(db: Database, guild_id: int, moderation_id: int) -> Optional[Moderation]:
    row = await db.fetchone(
        "SELECT * FROM moderations WHERE guild_id = $1 AND id = $2", guild_id, moderation_id
    )
    return Moderation._from_row(row) if row else None


async def get_active(
    db: Database, guild_id: int, user_id: int, action: ModerationAction
) -> Optional[Moderation]:
    row = await db.fetchone(
        "SELECT * FROM moderations WHERE guild_id = $1 AND user_id = $2 AND action = $3 AND active = TRUE"
        " ORDER BY created DESC LIMIT 1",
        guild_id,
        user_id,
        action.value,
    )
    return Moderation._from_row(row) if row else None


async def get_all_active(db: Database, guild_id: int, action: ModerationAction) -> list[Moderation]:
    """Every active case of this type in a guild, e.g. to move mutes to a new muted role."""
    rows = await db.fetchall(
        "SELECT * FROM moderations WHERE guild_id = $1 AND action = $2 AND active = TRUE",
        guild_id,
        action.value,
    )
    return [Moderation._from_row(row) for row in rows]


async def get_expired_active(db: Database, action: ModerationAction, now: int) -> list[Moderation]:
    """Active cases of this type, across every guild, whose expiry has passed."""
    rows = await db.fetchall(
        "SELECT * FROM moderations"
        " WHERE action = $1 AND active = TRUE AND expire_time IS NOT NULL AND expire_time <= $2",
        action.value,
        now,
    )
    return [Moderation._from_row(row) for row in rows]


async def get_strike_sum(db: Database, guild_id: int, user_id: int) -> int:
    row = await db.fetchone(
        "SELECT SUM(value) AS total FROM moderations"
        " WHERE guild_id = $1 AND user_id = $2 AND action IN ($3, $4)",
        guild_id,
        user_id,
        ModerationAction.STRIKE.value,
        ModerationAction.PARDON.value,
    )
    return int(row["total"]) if row and row["total"] is not None else 0


async def get_recent_by_others(
    db: Database, guild_id: int, user_id: int, exclude_moderator: int, since: int
) -> list[Moderation]:
    """Cases against this user since `since` by another moderator, limited to the
    actions that trigger the duplicate-moderation prompt."""
    rows = await db.fetchall(
        """
        SELECT * FROM moderations
        WHERE guild_id = $1 AND user_id = $2 AND created >= $3
          AND (moderator IS NULL OR moderator != $4)
          AND action = ANY($5::text[])
        ORDER BY created DESC
        """,
        guild_id,
        user_id,
        since,
        exclude_moderator,
        list(DUPLICATE_TRIGGER_ACTIONS),
    )
    return [Moderation._from_row(row) for row in rows]


async def list_for_user(db: Database, guild_id: int, user_id: int) -> list[Moderation]:
    rows = await db.fetchall(
        "SELECT * FROM moderations WHERE guild_id = $1 AND user_id = $2 ORDER BY created ASC",
        guild_id,
        user_id,
    )
    return [Moderation._from_row(row) for row in rows]


async def page(
    db: Database, guild_id: int, *, user_id: Optional[int] = None, limit: int = MODERATIONS_PER_PAGE, offset: int = 0
) -> tuple[list[Moderation], int]:
    """Newest first, optionally for one user, with the total count."""
    where = "guild_id = $1 AND ($2::bigint IS NULL OR user_id = $2)"
    rows = await db.fetchall(
        f"SELECT * FROM moderations WHERE {where} ORDER BY id DESC LIMIT $3 OFFSET $4",
        guild_id, user_id, limit, offset,
    )
    total = await db.fetchone(f"SELECT COUNT(*) AS total FROM moderations WHERE {where}", guild_id, user_id)
    return [Moderation._from_row(row) for row in rows], int(total["total"])


async def update(db: Database, moderation: Moderation) -> None:
    await db.execute(
        "UPDATE moderations SET reason = $1, comment = $2, expire_time = $3, value = $4 WHERE id = $5",
        moderation.reason,
        moderation.comment,
        moderation.expire_time,
        moderation.value,
        moderation.id,
    )


class CaseEditError(ValueError):
    pass


UNCHANGED: Any = object()


def apply_edit(
    moderation: Moderation,
    *,
    reason: Optional[str] = None,
    comment: Optional[str] = None,
    duration: Any = UNCHANGED,
    count: Optional[int] = None,
) -> None:
    """Applies an edit in place. `duration` is seconds, or None for permanent."""
    if reason is None and comment is None and duration is UNCHANGED and count is None:
        raise CaseEditError("You have to change at least one thing.")
    if duration is not UNCHANGED and not moderation.active:
        raise CaseEditError("You can't change the duration of a case that isn't active anymore.")
    if count is not None and moderation.action not in (ModerationAction.STRIKE, ModerationAction.PARDON):
        raise CaseEditError("Only strike and pardon cases have a count.")
    if reason is not None:
        moderation.reason = reason
    if comment is not None:
        moderation.comment = comment
    if duration is not UNCHANGED:
        moderation.expire_time = moderation.created + duration if duration else None
    if count is not None:
        moderation.value = -count if moderation.action is ModerationAction.PARDON else count


async def delete(db: Database, guild_id: int, moderation_id: int) -> int:
    return await db.execute(
        "DELETE FROM moderations WHERE guild_id = $1 AND id = $2", guild_id, moderation_id
    )


async def clear_for_user(db: Database, guild_id: int, user_id: int) -> int:
    return await db.execute(
        "DELETE FROM moderations WHERE guild_id = $1 AND user_id = $2", guild_id, user_id
    )


async def count_for_user(db: Database, guild_id: int, user_id: int) -> int:
    row = await db.fetchone(
        "SELECT COUNT(*) AS total FROM moderations WHERE guild_id = $1 AND user_id = $2",
        guild_id,
        user_id,
    )
    return int(row["total"]) if row else 0


async def search_by_id(db: Database, guild_id: int, partial_id: str, limit: int = 5) -> list[Moderation]:
    rows = await db.fetchall(
        "SELECT * FROM moderations WHERE guild_id = $1 AND id::text LIKE $2 ORDER BY id DESC LIMIT $3",
        guild_id,
        f"%{partial_id}%",
        limit,
    )
    return [Moderation._from_row(row) for row in rows]


async def search_by_moderator(
    db: Database, guild_id: int, moderator_id: int, limit: int = 5
) -> list[Moderation]:
    rows = await db.fetchall(
        "SELECT * FROM moderations WHERE guild_id = $1 AND moderator = $2 ORDER BY created DESC LIMIT $3",
        guild_id,
        moderator_id,
        limit,
    )
    return [Moderation._from_row(row) for row in rows]


@dataclass
class Confirmation:
    id: Optional[int]
    data: dict[str, Any]
    expires: int

    @classmethod
    def _from_row(cls, row: dict[str, Any]) -> "Confirmation":
        return cls(id=row["id"], data=json.loads(row["data"]), expires=row["expires"])


async def create_confirmation(
    db: Database, data: dict[str, Any], ttl: int = CONFIRMATION_DURATION
) -> Confirmation:
    expires = int(time.time()) + ttl
    new_id = await db.insert(
        "INSERT INTO confirmations (data, expires) VALUES ($1, $2) RETURNING id",
        json.dumps(data),
        expires,
    )
    return Confirmation(id=new_id, data=data, expires=expires)


async def get_confirmation(db: Database, confirmation_id: int) -> Optional[Confirmation]:
    row = await db.fetchone("SELECT * FROM confirmations WHERE id = $1", confirmation_id)
    return Confirmation._from_row(row) if row else None


async def delete_confirmation(db: Database, confirmation_id: int) -> None:
    await db.execute("DELETE FROM confirmations WHERE id = $1", confirmation_id)


async def delete_expired_confirmations(db: Database) -> int:
    return await db.execute("DELETE FROM confirmations WHERE expires <= $1", int(time.time()))
