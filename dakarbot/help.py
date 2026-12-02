"""What /help lists: the commands the person asking can actually use where they asked,
grouped into a few sections. Built from the registered commands, so it can't drift."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, Optional

import discord

# Cog name -> section; cogs not listed fall under "Other".
SECTIONS = {
    "Currency": "Economy", "Shop": "Economy", "Leaderboard": "Economy",
    "Profile": "Economy", "Leveling": "Economy",
    "Gambling": "Games", "Duels": "Games", "Trivia": "Games",
    "Social": "Fun", "Fun": "Fun", "Translate": "Fun",
    "Utility": "Utility", "Reminders": "Utility", "About": "Utility",
    "Feedback": "Utility", "UserInfo": "Utility", "Guild": "Utility",
    "Moderation": "Moderation", "Lock": "Moderation", "BadWords": "Moderation", "AutoResponses": "Moderation",
    "Settings": "Server setup", "Admin": "Server setup",
}
SECTION_ORDER = ["Economy", "Games", "Fun", "Utility", "Moderation", "Server setup", "Other"]

# Owner-gated by a check rather than permissions, so only the owner should see them.
OWNER_COMMANDS = {"owner", "gifs"}

SETUP_TIPS = (
    "Start with `/settings overview`. Automod is off until you turn it on there."
    " With `/settings log-channel` you can choose where moderation cases are posted."
)


@dataclass(frozen=True)
class HelpCommand:
    label: str
    section: str
    contexts: frozenset
    integration_types: frozenset
    permissions: Optional[int]
    guild_ids: Optional[frozenset]
    owner_only: bool


@dataclass(frozen=True)
class Viewer:
    context: Optional[discord.InteractionContextType]
    guild_id: Optional[int]
    guild_installed: bool
    user_installed: bool
    permissions: Optional[discord.Permissions]
    is_owner: bool


def describe(command: discord.ApplicationCommand) -> HelpCommand:
    if isinstance(command, (discord.UserCommand, discord.MessageCommand)):
        label = f"`{command.name}` (Apps menu)"
    else:
        label = f"`/{command.name}`"
    perms = command.default_member_permissions
    return HelpCommand(
        label=label,
        section=SECTIONS.get(command.cog.qualified_name if command.cog else "", "Other"),
        contexts=frozenset(command.contexts or ()),
        integration_types=frozenset(command.integration_types or ()),
        permissions=perms.value if perms is not None else None,
        guild_ids=frozenset(command.guild_ids) if command.guild_ids else None,
        owner_only=command.name in OWNER_COMMANDS,
    )


def usable(command: HelpCommand, viewer: Viewer) -> bool:
    if command.owner_only and not viewer.is_owner:
        return False
    if command.guild_ids is not None and viewer.guild_id not in command.guild_ids:
        return False
    if viewer.context is not None and viewer.context not in command.contexts:
        return False
    installed = (
        (viewer.guild_installed and discord.IntegrationType.guild_install in command.integration_types)
        or (viewer.user_installed and discord.IntegrationType.user_install in command.integration_types)
    )
    if not installed:
        return False
    if command.permissions and viewer.permissions is not None and not viewer.permissions.administrator:
        return viewer.permissions.is_superset(discord.Permissions(command.permissions))
    return True


def build_sections(commands: Iterable[HelpCommand], viewer: Viewer) -> list[tuple[str, list[str]]]:
    grouped: dict[str, list[str]] = {}
    for command in commands:
        if usable(command, viewer):
            grouped.setdefault(command.section, []).append(command.label)
    return [(name, sorted(grouped[name])) for name in SECTION_ORDER if name in grouped]


def shows_setup_tips(viewer: Viewer) -> bool:
    return viewer.guild_installed and viewer.permissions is not None and viewer.permissions.manage_guild
