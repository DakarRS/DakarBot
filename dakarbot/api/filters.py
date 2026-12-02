"""Bad words and auto-responses. Saves replace the whole filter."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from ..filtering import models
from ..filtering.models import AutoResponse, BadWord, set_scope
from ..filtering.triggers import FilterError, TriggerType, parse_trigger
from ..moderation.duration import format_duration, parse_duration_option
from ..moderation.models import Punishment, PunishmentAction
from .access import AutoResponseArea, BadWordArea, Managed
from .deps import Bot, Snowflake, bad_request, not_found

router = APIRouter(prefix="/guilds/{guild_id}")

class FilterIn(BaseModel):
    trigger_type: TriggerType
    trigger: str = Field(min_length=1, max_length=1000)
    is_global: bool = False
    channel_ids: list[Snowflake] = []


class AutoResponseIn(FilterIn):
    response: str = Field(min_length=1, max_length=2000)


class BadWordIn(FilterIn):
    response: str = Field("disabled", max_length=2000)
    dm: Optional[str] = Field(None, max_length=2000)
    punishment: PunishmentAction = PunishmentAction.NONE
    duration: Optional[str] = None
    strike_count: Optional[int] = Field(None, ge=1, le=100)
    priority: int = 0


def _scoped(item: Any, body: FilterIn, managed: Managed) -> None:
    channel_ids = [managed.text_channel(c).id for c in body.channel_ids]
    try:
        set_scope(item, body.is_global, channel_ids)
    except FilterError as exc:
        raise bad_request(str(exc)) from None


def _trigger(body: FilterIn):
    try:
        return parse_trigger(body.trigger_type.value, body.trigger)
    except FilterError as exc:
        raise bad_request(str(exc)) from None


def _filter_out(item: Any) -> dict[str, Any]:
    return {
        "id": item.id,
        "trigger_type": item.trigger.type.value,
        "trigger": item.trigger.as_content_string(),
        "is_global": item.is_global,
        "channel_ids": [str(c) for c in item.channel_ids],
        "response": item.response,
    }


def _bad_word_out(word: BadWord) -> dict[str, Any]:
    p = word.punishment
    return {
        **_filter_out(word),
        "dm": word.dm,
        "punishment": p.action.value,
        "duration": format_duration(p.duration) if p.duration else None,
        "strike_count": p.count,
        "priority": word.priority,
    }


def _bad_word(body: BadWordIn, managed: Managed, word_id: Optional[int]) -> BadWord:
    try:
        duration = parse_duration_option(body.duration or None)
    except ValueError as exc:
        raise bad_request(str(exc)) from None
    word = BadWord(
        id=word_id,
        guild_id=managed.guild.id,
        trigger=_trigger(body),
        punishment=Punishment(body.punishment, duration, body.strike_count),
        response=body.response or "disabled",
        dm=body.dm or None,
        is_global=body.is_global,
        channel_ids=[],
        priority=body.priority,
    )
    _scoped(word, body, managed)
    return word


def _auto_response(body: AutoResponseIn, managed: Managed, response_id: Optional[int]) -> AutoResponse:
    item = AutoResponse(
        id=response_id, guild_id=managed.guild.id, trigger=_trigger(body), response=body.response,
        is_global=body.is_global, channel_ids=[],
    )
    _scoped(item, body, managed)
    return item


@router.get("/bad-words")
async def list_bad_words(managed: BadWordArea, bot: Bot) -> list[dict[str, Any]]:
    return [_bad_word_out(w) for w in await models.get_all_bad_words(bot.db, managed.guild.id)]


@router.post("/bad-words", status_code=201)
async def create_bad_word(body: BadWordIn, managed: BadWordArea, bot: Bot) -> dict[str, Any]:
    return _bad_word_out(await models.create_bad_word(bot.db, _bad_word(body, managed, None)))


@router.put("/bad-words/{word_id}")
async def update_bad_word(word_id: int, body: BadWordIn, managed: BadWordArea, bot: Bot) -> dict[str, Any]:
    if await models.get_bad_word(bot.db, managed.guild.id, word_id) is None:
        raise not_found("That bad word doesn't exist.")
    word = _bad_word(body, managed, word_id)
    await models.update_bad_word(bot.db, word)
    return _bad_word_out(word)


@router.delete("/bad-words/{word_id}", status_code=204)
async def delete_bad_word(word_id: int, managed: BadWordArea, bot: Bot) -> Response:
    if await models.get_bad_word(bot.db, managed.guild.id, word_id) is None:
        raise not_found("That bad word doesn't exist.")
    await models.delete_bad_word(bot.db, managed.guild.id, word_id)
    return Response(status_code=204)


@router.get("/auto-responses")
async def list_auto_responses(managed: AutoResponseArea, bot: Bot) -> list[dict[str, Any]]:
    return [_filter_out(r) for r in await models.get_all_auto_responses(bot.db, managed.guild.id)]


@router.post("/auto-responses", status_code=201)
async def create_auto_response(body: AutoResponseIn, managed: AutoResponseArea, bot: Bot) -> dict[str, Any]:
    return _filter_out(await models.create_auto_response(bot.db, _auto_response(body, managed, None)))


@router.put("/auto-responses/{response_id}")
async def update_auto_response(response_id: int, body: AutoResponseIn, managed: AutoResponseArea, bot: Bot) -> dict[str, Any]:
    if await models.get_auto_response(bot.db, managed.guild.id, response_id) is None:
        raise not_found("That auto-response doesn't exist.")
    item = _auto_response(body, managed, response_id)
    await models.update_auto_response(bot.db, item)
    return _filter_out(item)


@router.delete("/auto-responses/{response_id}", status_code=204)
async def delete_auto_response(response_id: int, managed: AutoResponseArea, bot: Bot) -> Response:
    if await models.get_auto_response(bot.db, managed.guild.id, response_id) is None:
        raise not_found("That auto-response doesn't exist.")
    await models.delete_auto_response(bot.db, managed.guild.id, response_id)
    return Response(status_code=204)
