"""Implementation for /moderation edit."""
from typing import TYPE_CHECKING, Optional

import discord

from dakarbot.moderation import models
from dakarbot.moderation.display import build_case_view

from dakarbot.moderation.duration import parse_duration_option

if TYPE_CHECKING:
    from ..base import ModerationCog


async def run(
    cog: "ModerationCog",
    ctx: discord.ApplicationContext,
    id: int,
    reason: Optional[str],
    comment: Optional[str],
    duration: Optional[str],
    count: Optional[int],
) -> None:
    record = await models.get(cog.db, ctx.guild.id, id)
    if record is None:
        await ctx.respond(f"No moderation with id #{id} found.", ephemeral=True)
        return
    try:
        new_duration = parse_duration_option(duration) if duration is not None else models.UNCHANGED
        models.apply_edit(record, reason=reason, comment=comment, duration=new_duration, count=count)
    except ValueError as exc:
        await ctx.respond(str(exc), ephemeral=True)
        return
    await models.update(cog.db, record)
    await ctx.respond(view=build_case_view(record), ephemeral=True)
