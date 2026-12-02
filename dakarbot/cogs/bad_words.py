"""/bad-word: filters that delete matching messages and can punish the sender.

No `from __future__ import annotations`: pycord reads discord.Option(...) off the raw
annotations.
"""
from typing import Optional

import discord

from ..bot import DakarBot, DakarCog
from ..filtering import models
from ..filtering.models import BadWord, edit_trigger, set_scope
from ..filtering.triggers import parse_trigger
from ..moderation.duration import parse_duration_option
from ..moderation.models import Punishment, PunishmentAction
from ._filters_ui import (
    MANAGE_GUILD,
    TRIGGER_TYPE_CHOICES,
    autocomplete,
    channel_ids,
    detail_view,
    scope_text,
    send_chunked,
    show_with_delete,
)

PUNISHMENT_CHOICES = [discord.OptionChoice(name=a.value.title(), value=a.value) for a in PunishmentAction]

_id_autocomplete = autocomplete(models.get_all_bad_words)


def _detail(word: BadWord) -> str:
    punishment = word.punishment
    lines = [
        f"## Bad-word #{word.id}",
        f"**Trigger:** {word.trigger.as_string()}",
        f"**Scope:** {scope_text(word.is_global, word.channel_ids)}",
        f"**Punishment:** {punishment.action.value}"
        + (f" for {punishment.duration}s" if punishment.duration else "")
        + (f" (x{punishment.count})" if punishment.count else ""),
        f"**Priority:** {word.priority}",
        f"**Response:** {word.response}",
    ]
    if word.dm:
        lines.append(f"**DM:** {word.dm}")
    return "\n".join(lines)


def _updated_punishment(
    current: Punishment, action: Optional[str], duration: Optional[str], count: Optional[int]
) -> Punishment:
    return Punishment(
        action=PunishmentAction(action) if action is not None else current.action,
        duration=parse_duration_option(duration) if duration is not None else current.duration,
        count=count if count is not None else current.count,
    )


class BadWordsCog(DakarCog, name="BadWords"):
    bad_word = discord.SlashCommandGroup(
        "bad-word", "Manage the words and phrases that get filtered.", default_member_permissions=MANAGE_GUILD
    )

    async def _get(self, ctx: discord.ApplicationContext, id: int) -> Optional[BadWord]:
        word = await models.get_bad_word(self.db, ctx.guild.id, id)
        if word is None:
            await ctx.respond(f"No bad-word with id #{id} found.", ephemeral=True)
        return word

    @bad_word.command(name="add", description="Add a new bad-word filter.")
    async def add(
        self,
        ctx: discord.ApplicationContext,
        trigger_type: discord.Option(str, description="How a message should match", choices=TRIGGER_TYPE_CHOICES),
        trigger: discord.Option(str, description="What to look for in a message"),
        global_: discord.Option(bool, description="Apply to every channel?", name="global", default=False),
        channel: discord.Option(
            discord.TextChannel, description="Channel to scope this to (if not global)", required=False, default=None
        ),
        response: discord.Option(
            str, description="What to reply when it matches ('disabled' for no reply)", required=False, default="disabled"
        ),
        punishment: discord.Option(str, description="Punishment to apply", choices=PUNISHMENT_CHOICES, default="none"),
        duration: discord.Option(str, description="e.g. '1d' (mute/ban only)", required=False, default=None),
        strike_count: discord.Option(
            int, description="Strikes to apply (strike punishment only)", required=False, default=None
        ),
        priority: discord.Option(int, description="Filters with a higher priority are checked first", default=0),
        dm: discord.Option(str, description="DM to send to the user", required=False, default=None),
    ) -> None:
        try:
            word = BadWord(
                id=None,
                guild_id=ctx.guild.id,
                trigger=parse_trigger(trigger_type, trigger),
                punishment=Punishment(PunishmentAction(punishment), parse_duration_option(duration), strike_count),
                response=response or "disabled",
                dm=dm,
                is_global=global_,
                channel_ids=[],
                priority=priority,
            )
            set_scope(word, None, channel_ids(channel))
        except ValueError as exc:
            await ctx.respond(str(exc), ephemeral=True)
            return
        word = await models.create_bad_word(self.db, word)
        await ctx.respond(view=detail_view(_detail(word), discord.Color.green()))

    @bad_word.command(name="edit", description="Edit an existing bad-word filter.")
    async def edit(
        self,
        ctx: discord.ApplicationContext,
        id: discord.Option(int, description="Bad-word id", autocomplete=_id_autocomplete),
        trigger_type: discord.Option(
            str, description="How a message should match", choices=TRIGGER_TYPE_CHOICES, required=False, default=None
        ),
        trigger: discord.Option(str, description="What to look for in a message", required=False, default=None),
        global_: discord.Option(
            bool, description="Apply to every channel?", name="global", required=False, default=None
        ),
        channel: discord.Option(
            discord.TextChannel, description="Channel to scope this to (if not global)", required=False, default=None
        ),
        response: discord.Option(
            str, description="What to reply when it matches ('disabled' for no reply)", required=False, default=None
        ),
        punishment: discord.Option(
            str, description="Punishment to apply", choices=PUNISHMENT_CHOICES, required=False, default=None
        ),
        duration: discord.Option(str, description="e.g. '1d' (mute/ban only)", required=False, default=None),
        strike_count: discord.Option(
            int, description="Strikes to apply (strike punishment only)", required=False, default=None
        ),
        priority: discord.Option(
            int, description="Filters with a higher priority are checked first", required=False, default=None
        ),
        dm: discord.Option(str, description="DM to send to the user ('disabled' for none)",
                           required=False, default=None),
    ) -> None:
        word = await self._get(ctx, id)
        if word is None:
            return
        try:
            edit_trigger(word, trigger_type, trigger)
            set_scope(word, global_, channel_ids(channel))
            word.punishment = _updated_punishment(word.punishment, punishment, duration, strike_count)
        except ValueError as exc:
            await ctx.respond(str(exc), ephemeral=True)
            return
        if response is not None:
            word.response = response
        if priority is not None:
            word.priority = priority
        if dm is not None:
            word.dm = None if dm == "disabled" else dm

        await models.update_bad_word(self.db, word)
        await ctx.respond(view=detail_view(_detail(word), discord.Color.green()))

    @bad_word.command(name="delete", description="Delete a bad-word filter.")
    async def delete(
        self,
        ctx: discord.ApplicationContext,
        id: discord.Option(int, description="Bad-word id", autocomplete=_id_autocomplete),
    ) -> None:
        if await self._get(ctx, id) is None:
            return
        await models.delete_bad_word(self.db, ctx.guild.id, id)
        await ctx.respond(f"Deleted bad-word #{id}.")

    @bad_word.command(name="show", description="Show a single bad-word filter.")
    async def show(
        self,
        ctx: discord.ApplicationContext,
        id: discord.Option(int, description="Bad-word id", autocomplete=_id_autocomplete),
    ) -> None:
        word = await self._get(ctx, id)
        if word is None:
            return
        await show_with_delete(
            ctx, _detail(word), lambda: models.delete_bad_word(self.db, ctx.guild.id, id), f"Deleted bad-word #{id}."
        )

    @bad_word.command(name="list", description="List all bad-word filters in this server.")
    async def list_words(self, ctx: discord.ApplicationContext) -> None:
        words = await models.get_all_bad_words(self.db, ctx.guild.id)
        lines = [
            f"**#{w.id}** {scope_text(w.is_global, w.channel_ids)} — {w.trigger.as_string()} → {w.punishment.action.value}"
            for w in words
        ]
        await send_chunked(ctx, "Bad-words", lines)


def setup(bot: DakarBot) -> None:
    bot.add_cog(BadWordsCog(bot))
