"""The signed-in user, their servers, and each server's settings."""
from __future__ import annotations

from typing import Any, Literal, Optional

import discord
from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from ..about import build_invite_url
from ..economy.balances import DEFAULT_CURRENCY_NAME
from ..guild_settings import DISABLED
from ..moderation import muted_role
from ..moderation.duration import format_duration, parse_duration_option
from ..moderation.models import Punishment, PunishmentAction
from ..permissions import can_post
from .access import AnyArea, SettingsArea, allowed_areas
from .auth import CurrentUser
from .deps import Bot, Snowflake, bad_request, not_found

router = APIRouter()

LADDER_ACTIONS = Literal["ban", "kick", "mute", "softban"]


def guild_summary(guild: discord.Guild) -> dict[str, Any]:
    return {"id": str(guild.id), "name": guild.name, "icon_url": guild.icon.url if guild.icon else None}


@router.get("/me")
async def me(user: CurrentUser, bot: Bot) -> dict[str, Any]:
    guilds = [g for g in bot.guilds if allowed_areas(bot, g.get_member(user.id))]
    return {
        "user": {"id": str(user.id), "name": user.username, "avatar_url": user.avatar_url},
        "guilds": [guild_summary(g) for g in sorted(guilds, key=lambda g: g.name.lower())],
        "owner": await bot.is_owner(user),
        "invite_url": build_invite_url(bot.application_id) if bot.application_id else None,
    }


@router.get("/guilds/{guild_id}")
async def guild_overview(managed: AnyArea) -> dict[str, Any]:
    guild = managed.guild
    overview = {**guild_summary(guild), "support": managed.member is None, "areas": managed.areas,
                "channels": [], "roles": []}
    if managed.areas == ["moderation"]:  # Cases don't need them, and a moderator may not see every channel.
        return overview
    return {
        **overview,
        "channels": [
            {"id": str(c.id), "name": c.name, "postable": can_post(c)}
            for c in sorted(guild.text_channels, key=lambda c: c.position)
        ],
        "roles": [
            {"id": str(r.id), "name": r.name, "color": str(r.color) if r.color.value else None}
            for r in sorted(guild.roles, key=lambda r: r.position, reverse=True)
            if not r.is_default() and not r.managed
        ],
    }


# ---- settings ----

def _duration_text(seconds: int) -> Optional[str]:
    return format_duration(seconds) if seconds >= 0 else None


def _threshold(value: int) -> Optional[int]:
    return value if value >= 0 else None


class SettingsPatch(BaseModel):
    log_channel_id: Optional[Snowflake] = None
    message_log_channel_id: Optional[Snowflake] = None
    join_log_channel_id: Optional[Snowflake] = None
    currency_log_channel_id: Optional[Snowflake] = None
    currency_name: Optional[str] = Field(None, max_length=32)
    rob_enabled: bool = False
    level_up_target: str = "here"
    caps_enabled: bool = False
    anti_spam: Optional[int] = Field(None, ge=1, le=60)
    similar_messages: Optional[int] = Field(None, ge=1, le=60)
    link_cooldown: Optional[str] = None
    attachment_cooldown: Optional[str] = None
    invites_allowed: bool = True
    invite_overrides: dict[Snowflake, Optional[bool]] = {}
    protected_role_ids: list[Snowflake] = []


_LOG_CHANNELS = ("log_channel_id", "message_log_channel_id", "join_log_channel_id", "currency_log_channel_id")


async def _read_settings(bot: Any, guild_id: int) -> dict[str, Any]:
    gs = bot.guild_settings
    target = await gs.get_level_up_target(guild_id)
    return {
        **{field: _id(await getattr(gs, f"get_{field}")(guild_id)) for field in _LOG_CHANNELS},
        "currency_name": await gs.get_currency_name(guild_id),
        "default_currency_name": DEFAULT_CURRENCY_NAME,
        "rob_enabled": await gs.get_rob_enabled(guild_id),
        "level_up_target": "here" if target is None else str(target),
        "caps_enabled": await gs.get_caps_enabled(guild_id),
        "anti_spam": _threshold(await gs.get_anti_spam(guild_id)),
        "similar_messages": _threshold(await gs.get_similar_messages(guild_id)),
        "link_cooldown": _duration_text(await gs.get_link_cooldown(guild_id)),
        "attachment_cooldown": _duration_text(await gs.get_attachment_cooldown(guild_id)),
        "invites_allowed": await gs.get_invites_allowed(guild_id),
        "invite_overrides": {str(k): v for k, v in (await gs.get_all_channel_invite_overrides(guild_id)).items()},
        "protected_role_ids": sorted(str(r) for r in await gs.get_protected_role_ids(guild_id)),
        "muted_role_id": _id(await gs.get_muted_role_id(guild_id)),
    }


def _id(value: Optional[int]) -> Optional[str]:
    return str(value) if value else None


def _cooldown(text: Optional[str]) -> int:
    try:
        seconds = parse_duration_option(text or None)
    except ValueError as exc:
        raise bad_request(str(exc)) from None
    return seconds if seconds is not None else DISABLED


@router.get("/guilds/{guild_id}/settings")
async def get_settings(managed: SettingsArea, bot: Bot) -> dict[str, Any]:
    return await _read_settings(bot, managed.guild.id)


@router.patch("/guilds/{guild_id}/settings")
async def patch_settings(body: SettingsPatch, managed: SettingsArea, bot: Bot) -> dict[str, Any]:
    """Validates every given field first, then saves them."""
    gs, guild_id = bot.guild_settings, managed.guild.id
    given = body.model_fields_set
    writes = []

    for field in _LOG_CHANNELS:
        if field in given:
            channel_id = getattr(body, field)
            if channel_id is not None and not can_post(managed.text_channel(channel_id)):
                raise bad_request("I can't send messages in that channel.")
            writes.append((getattr(gs, f"set_{field}"), channel_id))
    if "currency_name" in given:
        writes.append((gs.set_currency_name, (body.currency_name or "").strip() or None))
    if "rob_enabled" in given:
        writes.append((gs.set_rob_enabled, body.rob_enabled))
    if "level_up_target" in given:
        target = body.level_up_target
        if target == "here":
            writes.append((gs.set_level_up_target, None))
        elif target == "off":
            writes.append((gs.set_level_up_target, "off"))
        else:
            channel_id = int(target) if target.isdigit() else 0
            writes.append((gs.set_level_up_target, managed.text_channel(channel_id).id))
    if "caps_enabled" in given:
        writes.append((gs.set_caps_enabled, body.caps_enabled))
    if "anti_spam" in given:
        writes.append((gs.set_anti_spam, body.anti_spam or DISABLED))
    if "similar_messages" in given:
        writes.append((gs.set_similar_messages, body.similar_messages or DISABLED))
    if "link_cooldown" in given:
        writes.append((gs.set_link_cooldown, _cooldown(body.link_cooldown)))
    if "attachment_cooldown" in given:
        writes.append((gs.set_attachment_cooldown, _cooldown(body.attachment_cooldown)))
    if "invites_allowed" in given:
        writes.append((gs.set_invites_allowed, body.invites_allowed))
    if "protected_role_ids" in given:
        writes.append((gs.set_protected_role_ids, {managed.role(r).id for r in body.protected_role_ids}))

    overrides = [(managed.text_channel(c).id, allowed) for c, allowed in body.invite_overrides.items()]

    for setter, value in writes:
        await setter(guild_id, value)
    for channel_id, allowed in overrides:
        await gs.set_channel_invites_override(guild_id, channel_id, allowed)
    return await _read_settings(bot, guild_id)


# ---- punishment ladder ----

class PunishmentIn(BaseModel):
    action: LADDER_ACTIONS
    duration: Optional[str] = None


@router.get("/guilds/{guild_id}/punishments")
async def get_punishments(managed: SettingsArea, bot: Bot) -> list[dict[str, Any]]:
    ladder = await bot.guild_settings.get_punishment_ladder(managed.guild.id)
    return [
        {"strikes": strikes, "action": p.action.value, "duration": format_duration(p.duration) if p.duration else None}
        for strikes, p in sorted(ladder.items())
    ]


@router.put("/guilds/{guild_id}/punishments/{strikes}")
async def put_punishment(strikes: int, body: PunishmentIn, managed: SettingsArea, bot: Bot) -> list[dict[str, Any]]:
    if strikes < 1:
        raise bad_request("The strike count must be at least 1.")
    try:
        duration = parse_duration_option(body.duration or None)
    except ValueError as exc:
        raise bad_request(str(exc)) from None
    punishment = Punishment(PunishmentAction(body.action), duration=duration, count=strikes)
    await bot.guild_settings.set_punishment(managed.guild.id, strikes, punishment)
    return await get_punishments(managed, bot)


@router.delete("/guilds/{guild_id}/punishments/{strikes}")
async def delete_punishment(strikes: int, managed: SettingsArea, bot: Bot) -> list[dict[str, Any]]:
    if not await bot.guild_settings.remove_punishment(managed.guild.id, strikes):
        raise not_found("There's no punishment at that strike count.")
    return await get_punishments(managed, bot)


# ---- muted role ----

class MutedRoleIn(BaseModel):
    role_id: Optional[Snowflake] = None
    create: bool = False


@router.put("/guilds/{guild_id}/muted-role")
async def put_muted_role(body: MutedRoleIn, managed: SettingsArea, bot: Bot) -> dict[str, Any]:
    guild, gs = managed.guild, bot.guild_settings
    if body.create:
        role = await guild.create_role(name="Muted", hoist=False, reason="Muted role setup from the dashboard")
    elif body.role_id is not None:
        role = managed.role(body.role_id)
    else:
        await gs.set_muted_role_id(guild.id, None)
        return await _read_settings(bot, guild.id)
    try:
        await muted_role.apply(bot.db, gs, guild, role)
    except muted_role.MutedRoleError as exc:
        raise bad_request(str(exc)) from None
    return await _read_settings(bot, guild.id)


@router.get("/healthz", include_in_schema=False)
async def healthz() -> Response:
    return Response(status_code=204)
