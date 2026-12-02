"""Public data for the website: bot info and the command list, built from the
registered commands so it can't drift."""
from __future__ import annotations

from functools import lru_cache
from typing import Any, Iterable

import discord
from fastapi import APIRouter

from .. import settings
from ..about import build_invite_url
from ..help import OWNER_COMMANDS, SECTION_ORDER, describe
from .deps import Bot

router = APIRouter()


def _permission_names(permissions: discord.Permissions | None) -> list[str]:
    if permissions is None:
        return []
    return [name.replace("_", " ").title().replace("Guild", "Server") for name, value in permissions if value]


def _options(command: Any) -> list[dict[str, Any]]:
    return [
        {"name": o.name, "description": o.description, "required": o.required,
         "choices": [c.name for c in o.choices or ()]}
        for o in getattr(command, "options", None) or ()
    ]


def _subcommands(command: Any) -> Iterable[dict[str, Any]]:
    for sub in getattr(command, "subcommands", None) or ():
        if isinstance(sub, discord.SlashCommandGroup):
            yield from _subcommands(sub)
        else:
            yield {"name": f"/{sub.qualified_name}", "description": sub.description,
                   "options": _options(sub)}


def build_command_list(commands: Iterable[discord.ApplicationCommand]) -> list[dict[str, Any]]:
    sections: dict[str, list[dict[str, Any]]] = {}
    for command in commands:
        if command.name in OWNER_COMMANDS or command.guild_ids:
            continue
        info = describe(command)
        is_slash = isinstance(command, discord.SlashCommand | discord.SlashCommandGroup)
        sections.setdefault(info.section, []).append({
            "name": f"/{command.name}" if is_slash else command.name,
            "description": getattr(command, "description", "") if is_slash else "Apps menu",
            "permissions": _permission_names(command.default_member_permissions),
            "user_app": discord.IntegrationType.user_install in info.integration_types,
            "options": [] if isinstance(command, discord.SlashCommandGroup) else _options(command),
            "subcommands": list(_subcommands(command)),
        })
    return [
        {"section": name, "commands": sorted(sections[name], key=lambda c: c["name"])}
        for name in SECTION_ORDER if name in sections
    ]


@lru_cache(maxsize=1)
def _cached_commands(bot: Any) -> list[dict[str, Any]]:
    return build_command_list(bot.pending_application_commands)


@router.get("/bot")
async def bot_info(bot: Bot) -> dict[str, Any]:
    user = bot.user
    return {
        "name": user.name if user else "DakarBot",
        "avatar_url": user.display_avatar.url if user else None,
        "servers": len(bot.guilds),
        "invite_url": build_invite_url(bot.application_id) if bot.application_id else None,
        "support_url": settings.SUPPORT_URL,
    }


@router.get("/commands")
async def commands(bot: Bot) -> list[dict[str, Any]]:
    return _cached_commands(bot)
