"""How moderation cases look in Discord."""
from __future__ import annotations

import discord

from ..ui import LayoutView
from .duration import format_duration
from .models import Moderation, ModerationAction

# Red for bans, green for anything that undoes a punishment, orange for the rest.
_ACTION_COLORS: dict[ModerationAction, discord.Color] = {
    ModerationAction.BAN: discord.Color.red(),
    ModerationAction.KICK: discord.Color.orange(),
    ModerationAction.MUTE: discord.Color.orange(),
    ModerationAction.SOFTBAN: discord.Color.orange(),
    ModerationAction.STRIKE: discord.Color.orange(),
    ModerationAction.UNBAN: discord.Color.green(),
    ModerationAction.UNMUTE: discord.Color.green(),
    ModerationAction.PARDON: discord.Color.green(),
}


def resolve_action_color(action: ModerationAction) -> discord.Color:
    return _ACTION_COLORS.get(action, discord.Color.blue())


def describe_case_line(moderation: Moderation) -> str:
    """A case as one list entry, for case lists and the duplicate warning."""
    line = f"**{moderation.action.value}** by <@{moderation.moderator}> <t:{moderation.created}:R>"
    if moderation.action in (ModerationAction.STRIKE, ModerationAction.PARDON):
        line += f" ({moderation.value:+d})"
    if moderation.duration:
        line += f" for {format_duration(moderation.duration)}"
    reason = (moderation.reason or "")[:200]
    if reason:
        line += f"\n{reason}"
    return line


def build_case_container(moderation: Moderation) -> discord.ui.Container:
    detail_lines = [
        f"**Moderator:** {f'<@{moderation.moderator}>' if moderation.moderator else 'Unknown'}",
        f"**Created:** <t:{moderation.created}:f>",
    ]
    if moderation.duration:
        detail_lines.append(f"**Duration:** {format_duration(moderation.duration)}")
    if moderation.action in (ModerationAction.STRIKE, ModerationAction.PARDON):
        detail_lines.append(f"**Value:** {moderation.value:+d}")
    if moderation.comment:
        detail_lines.append(f"**Comment:** {moderation.comment}")

    return discord.ui.Container(
        discord.ui.TextDisplay(f"## Case #{moderation.id} — {moderation.action.value.upper()}"),
        discord.ui.TextDisplay(f"<@{moderation.user_id}>\n{moderation.reason}"),
        discord.ui.Separator(),
        discord.ui.TextDisplay("\n".join(detail_lines)),
        discord.ui.TextDisplay("-# Active" if moderation.active else "-# Inactive"),
        color=resolve_action_color(moderation.action),
    )


def build_case_view(moderation: Moderation) -> LayoutView:
    return LayoutView(build_case_container(moderation))
