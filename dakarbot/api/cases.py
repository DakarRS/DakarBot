"""Moderation cases: browse, edit and delete. Edits follow the same rules as
/moderation edit."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field

from ..moderation import models
from ..moderation.duration import format_duration, parse_duration_option
from ..moderation.models import MODERATIONS_PER_PAGE, Moderation
from .access import ManagedGuild
from .deps import Bot, Snowflake, bad_request, not_found

router = APIRouter(prefix="/guilds/{guild_id}/cases")


def _name(bot: Any, user_id: Optional[int]) -> Optional[str]:
    user = bot.get_user(user_id) if user_id else None
    return user.name if user else None


def _case_out(bot: Any, case: Moderation) -> dict[str, Any]:
    return {
        "id": case.id,
        "action": case.action.value,
        "user_id": str(case.user_id),
        "user_name": _name(bot, case.user_id),
        "moderator_id": str(case.moderator) if case.moderator else None,
        "moderator_name": _name(bot, case.moderator),
        "created": case.created,
        "expire_time": case.expire_time,
        "duration": format_duration(case.duration) if case.duration else None,
        "count": abs(case.value) if case.value else None,
        "reason": case.reason,
        "comment": case.comment,
        "active": case.active,
    }


@router.get("")
async def list_cases(
    managed: ManagedGuild, bot: Bot, user_id: Optional[Snowflake] = None, page: int = Query(1, ge=1)
) -> dict[str, Any]:
    cases, total = await models.page(
        bot.db, managed.guild.id, user_id=user_id, offset=(page - 1) * MODERATIONS_PER_PAGE
    )
    return {"cases": [_case_out(bot, c) for c in cases], "total": total, "per_page": MODERATIONS_PER_PAGE}


class CaseEdit(BaseModel):
    reason: Optional[str] = Field(None, min_length=1, max_length=1000)
    comment: Optional[str] = Field(None, max_length=1000)
    duration: Optional[str] = None
    count: Optional[int] = Field(None, ge=1, le=100)


async def _get(bot: Any, guild_id: int, case_id: int) -> Moderation:
    case = await models.get(bot.db, guild_id, case_id)
    if case is None:
        raise not_found("That case doesn't exist.")
    return case


@router.patch("/{case_id}")
async def edit_case(case_id: int, body: CaseEdit, managed: ManagedGuild, bot: Bot) -> dict[str, Any]:
    """A missing duration leaves it as is; null or empty makes it permanent."""
    case = await _get(bot, managed.guild.id, case_id)
    try:
        duration = parse_duration_option(body.duration or None) if "duration" in body.model_fields_set else models.UNCHANGED
        models.apply_edit(case, reason=body.reason, comment=body.comment, duration=duration, count=body.count)
    except ValueError as exc:
        raise bad_request(str(exc)) from None
    await models.update(bot.db, case)
    return _case_out(bot, case)


@router.delete("/{case_id}", status_code=204)
async def delete_case(case_id: int, managed: ManagedGuild, bot: Bot) -> Response:
    await _get(bot, managed.guild.id, case_id)
    await models.delete(bot.db, managed.guild.id, case_id)
    return Response(status_code=204)
