"""Bot owner tools: every server, the blacklist and user lookup. A 404 for anyone else."""
from __future__ import annotations

from typing import Annotated, Any, Optional

import discord
from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, Field

from ..blacklist import BlacklistKind
from ..owner_tools import OwnerActionError, blacklist_target, find_user, mutual_servers
from .auth import CurrentUser
from .deps import Bot, Snowflake, bad_request, not_found
from .guilds import guild_summary

MAX_BIGINT = 2**63 - 1
Id = Annotated[Snowflake, Field(ge=1, le=MAX_BIGINT)]


async def require_owner(user: CurrentUser, bot: Bot) -> None:
    if not await bot.is_owner(user):
        raise not_found()


router = APIRouter(prefix="/owner", dependencies=[Depends(require_owner)])


def _server(guild: discord.Guild) -> dict[str, Any]:
    joined = guild.me.joined_at if guild.me else None
    return {
        **guild_summary(guild),
        "owner_id": str(guild.owner_id),
        "owner_name": guild.owner.name if guild.owner else None,
        "members": guild.member_count or 0,
        "text_channels": len(guild.text_channels),
        "voice_channels": len(guild.voice_channels),
        "created": int(guild.created_at.timestamp()),
        "joined": int(joined.timestamp()) if joined else None,
    }


def _get_guild(bot: Any, guild_id: int) -> discord.Guild:
    guild = bot.get_guild(guild_id)
    if guild is None:
        raise not_found("The bot isn't in that server.")
    return guild


@router.get("/servers")
async def list_servers(bot: Bot) -> list[dict[str, Any]]:
    return [_server(g) for g in sorted(bot.guilds, key=lambda g: g.member_count or 0, reverse=True)]


@router.post("/servers/{guild_id}/leave", status_code=204)
async def leave_server(guild_id: int, bot: Bot) -> Response:
    await _get_guild(bot, guild_id).leave()
    return Response(status_code=204)


class BlacklistIn(BaseModel):
    kind: BlacklistKind
    id: Id
    reason: Optional[str] = Field(None, max_length=500)


def _target_name(bot: Any, kind: BlacklistKind, target_id: int) -> Optional[str]:
    target = bot.get_user(target_id) if kind is BlacklistKind.USER else bot.get_guild(target_id)
    return target.name if target else None


@router.get("/blacklist")
async def list_blacklist(bot: Bot) -> list[dict[str, Any]]:
    return [
        {"kind": e.kind.value, "id": str(e.target_id), "name": _target_name(bot, e.kind, e.target_id) or e.name,
         "reason": e.reason, "created": e.created}
        for e in reversed(await bot.blacklist.list())
    ]


@router.post("/blacklist", status_code=201)
async def add_to_blacklist(body: BlacklistIn, bot: Bot) -> dict[str, Any]:
    try:
        left = await blacklist_target(bot, body.kind, body.id, (body.reason or "").strip() or None)
    except OwnerActionError as exc:
        raise bad_request(str(exc)) from None
    return {"left_server": left.name if left else None}


@router.delete("/blacklist/{kind}/{target_id}", status_code=204)
async def remove_from_blacklist(kind: BlacklistKind, target_id: Id, bot: Bot) -> Response:
    if not await bot.blacklist.remove(kind, target_id):
        raise not_found(f"That {kind.value} isn't blacklisted.")
    return Response(status_code=204)


@router.get("/users/{user_id}")
async def look_up_user(user_id: Id, bot: Bot) -> dict[str, Any]:
    user = await find_user(bot, user_id)
    if user is None:
        raise not_found("Couldn't find that user.")
    return {
        "id": str(user.id),
        "name": user.name,
        "avatar_url": user.display_avatar.url,
        "bot": user.bot,
        "created": int(user.created_at.timestamp()),
        "mutual_servers": [guild_summary(g) for g in mutual_servers(bot, user.id)],
        "blacklisted": bot.blacklist.is_blacklisted(BlacklistKind.USER, user.id),
        "owner": user.id in bot.owner_ids,
    }
