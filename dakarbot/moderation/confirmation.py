"""The "someone else just moderated this user" confirmation prompt. The callback is
bound to the view, so a pending prompt doesn't survive a restart.
"""
from __future__ import annotations

import time
from typing import Awaitable, Callable

import discord

from ..db import Database
from ..ui import ConfirmView
from .models import (
    CONFIRMATION_DURATION,
    MODERATION_WARN_DURATION,
    Confirmation,
    Moderation,
    ModerationTarget,
    delete_confirmation,
    get_recent_by_others,
)
from .display import describe_case_line

RECENT_MODERATIONS_SHOWN = 3


async def find_duplicate_moderations(
    db: Database, guild_id: int, user_id: int, invoking_moderator_id: int
) -> list[Moderation]:
    since = int(time.time()) - MODERATION_WARN_DURATION
    return await get_recent_by_others(db, guild_id, user_id, invoking_moderator_id, since)


def build_duplicate_warning_container(
    target: ModerationTarget, recent: list[Moderation]
) -> discord.ui.Container:
    lines = [describe_case_line(m) for m in recent[:RECENT_MODERATIONS_SHOWN]]
    return discord.ui.Container(
        discord.ui.TextDisplay("## Possible duplicate moderation"),
        discord.ui.TextDisplay(
            f"{target.mention} was recently moderated by someone else. Continue anyway?"
        ),
        discord.ui.Separator(),
        discord.ui.TextDisplay("\n\n".join(lines)),
        color=discord.Color.red(),
    )


class ConfirmationView(ConfirmView):
    def __init__(
        self,
        db: Database,
        confirmation: Confirmation,
        on_confirm: Callable[[], Awaitable[None]],
        container: discord.ui.Container,
        *,
        danger: bool = False,
    ):
        self.db = db
        self.confirmation = confirmation
        super().__init__(container, on_confirm, danger=danger, timeout=CONFIRMATION_DURATION)

    async def on_resolved(self) -> None:
        await delete_confirmation(self.db, self.confirmation.id)
