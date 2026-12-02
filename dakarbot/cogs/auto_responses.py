"""/auto-response: automatic replies to messages that match a trigger.

No `from __future__ import annotations`: pycord reads discord.Option(...) off the raw
annotations.
"""
from typing import Optional

import discord

from ..bot import DakarBot, DakarCog
from ..filtering import models
from ..filtering.models import AutoResponse, edit_trigger, set_scope
from ..filtering.triggers import parse_trigger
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

_id_autocomplete = autocomplete(models.get_all_auto_responses)


def _detail(response: AutoResponse) -> str:
    return "\n".join([
        f"## Auto-response #{response.id}",
        f"**Trigger:** {response.trigger.as_string()}",
        f"**Scope:** {scope_text(response.is_global, response.channel_ids)}",
        f"**Response:** {response.response}",
    ])


class AutoResponsesCog(DakarCog, name="AutoResponses"):
    auto_response = discord.SlashCommandGroup(
        "auto-response", "Manage automatic replies to certain messages.", default_member_permissions=MANAGE_GUILD
    )

    async def _get(self, ctx: discord.ApplicationContext, id: int) -> Optional[AutoResponse]:
        response = await models.get_auto_response(self.db, ctx.guild.id, id)
        if response is None:
            await ctx.respond(f"No auto-response with id #{id} found.", ephemeral=True)
        return response

    @auto_response.command(name="add", description="Add a new auto-response.")
    async def add(
        self,
        ctx: discord.ApplicationContext,
        trigger_type: discord.Option(str, description="How a message should match", choices=TRIGGER_TYPE_CHOICES),
        trigger: discord.Option(str, description="What to look for in a message"),
        response: discord.Option(str, description="What to reply with"),
        global_: discord.Option(bool, description="Apply to every channel?", name="global", default=False),
        channel: discord.Option(
            discord.TextChannel, description="Channel to scope this to (if not global)", required=False, default=None
        ),
    ) -> None:
        try:
            item = AutoResponse(
                id=None,
                guild_id=ctx.guild.id,
                trigger=parse_trigger(trigger_type, trigger),
                response=response,
                is_global=global_,
                channel_ids=[],
            )
            set_scope(item, None, channel_ids(channel))
        except ValueError as exc:
            await ctx.respond(str(exc), ephemeral=True)
            return
        item = await models.create_auto_response(self.db, item)
        await ctx.respond(view=detail_view(_detail(item), discord.Color.green()))

    @auto_response.command(name="edit", description="Edit an existing auto-response.")
    async def edit(
        self,
        ctx: discord.ApplicationContext,
        id: discord.Option(int, description="Auto-response id", autocomplete=_id_autocomplete),
        trigger_type: discord.Option(
            str, description="How a message should match", choices=TRIGGER_TYPE_CHOICES, required=False, default=None
        ),
        trigger: discord.Option(str, description="What to look for in a message", required=False, default=None),
        response: discord.Option(str, description="What to reply with", required=False, default=None),
        global_: discord.Option(
            bool, description="Apply to every channel?", name="global", required=False, default=None
        ),
        channel: discord.Option(
            discord.TextChannel, description="Channel to scope this to (if not global)", required=False, default=None
        ),
    ) -> None:
        item = await self._get(ctx, id)
        if item is None:
            return
        try:
            edit_trigger(item, trigger_type, trigger)
            set_scope(item, global_, channel_ids(channel))
        except ValueError as exc:
            await ctx.respond(str(exc), ephemeral=True)
            return
        if response is not None:
            item.response = response
        await models.update_auto_response(self.db, item)
        await ctx.respond(view=detail_view(_detail(item), discord.Color.green()))

    @auto_response.command(name="delete", description="Delete an auto-response.")
    async def delete(
        self,
        ctx: discord.ApplicationContext,
        id: discord.Option(int, description="Auto-response id", autocomplete=_id_autocomplete),
    ) -> None:
        if await self._get(ctx, id) is None:
            return
        await models.delete_auto_response(self.db, ctx.guild.id, id)
        await ctx.respond(f"Deleted auto-response #{id}.")

    @auto_response.command(name="show", description="Show a single auto-response.")
    async def show(
        self,
        ctx: discord.ApplicationContext,
        id: discord.Option(int, description="Auto-response id", autocomplete=_id_autocomplete),
    ) -> None:
        item = await self._get(ctx, id)
        if item is None:
            return
        await show_with_delete(
            ctx, _detail(item), lambda: models.delete_auto_response(self.db, ctx.guild.id, id),
            f"Deleted auto-response #{id}.",
        )

    @auto_response.command(name="list", description="List all auto-responses in this server.")
    async def list_responses(self, ctx: discord.ApplicationContext) -> None:
        items = await models.get_all_auto_responses(self.db, ctx.guild.id)
        lines = [f"**#{r.id}** {scope_text(r.is_global, r.channel_ids)} — {r.trigger.as_string()}" for r in items]
        await send_chunked(ctx, "Auto-responses", lines)


def setup(bot: DakarBot) -> None:
    bot.add_cog(AutoResponsesCog(bot))
