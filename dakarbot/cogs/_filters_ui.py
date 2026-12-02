"""Shared pieces of the /bad-word and /auto-response commands."""
from typing import Awaitable, Callable, Optional

import discord

from ..ui import LayoutView, format_list_or_inline

MANAGE_GUILD = discord.Permissions(manage_guild=True)

TRIGGER_TYPE_CHOICES = [
    discord.OptionChoice(name="Include (substring)", value="include"),
    discord.OptionChoice(name="Match (exact)", value="match"),
    discord.OptionChoice(name="Regex", value="regex"),
    discord.OptionChoice(name="Phishing domain", value="phishing"),
]

_LIST_CHUNK_SIZE = 3800


def autocomplete(load: Callable) -> Callable[[discord.AutocompleteContext], Awaitable[list[discord.OptionChoice]]]:
    """Options listing a guild's filters, from `load(db, guild_id)`."""
    async def _complete(ctx: discord.AutocompleteContext) -> list[discord.OptionChoice]:
        db = ctx.interaction.client.db
        guild_id = ctx.interaction.guild_id
        if guild_id is None or db is None:
            return []
        items = await load(db, guild_id)
        return [
            discord.OptionChoice(name=f"#{i.id} - {i.trigger.as_content_string()[:80]}", value=str(i.id))
            for i in items[:25]
        ]
    return _complete


def channel_ids(channel: Optional[discord.abc.GuildChannel]) -> Optional[list[int]]:
    return [channel.id] if channel else None


def scope_text(is_global: bool, ids: list[int]) -> str:
    if is_global:
        return "global"
    return format_list_or_inline([f"<#{c}>" for c in ids])


def detail_view(text: str, color: discord.Color, *items: discord.ui.Item, timeout: float = 180) -> LayoutView:
    return LayoutView(discord.ui.Container(discord.ui.TextDisplay(text), color=color), *items, timeout=timeout)


async def show_with_delete(
    ctx: discord.ApplicationContext, text: str, delete: Callable[[], Awaitable[None]], deleted_text: str
) -> None:
    button = discord.ui.Button(label="Delete", style=discord.ButtonStyle.danger)

    async def _delete(interaction: discord.Interaction) -> None:
        await delete()
        await interaction.response.edit_message(view=LayoutView(discord.ui.TextDisplay(deleted_text)))

    button.callback = _delete
    view = detail_view(text, discord.Color.blue(), discord.ui.ActionRow(button))
    await ctx.respond(view=view, ephemeral=True)


async def send_chunked(ctx: discord.ApplicationContext, title: str, lines: list[str]) -> None:
    if not lines:
        await ctx.respond(f"No {title.lower()} configured.", ephemeral=True)
        return

    chunks: list[str] = []
    current = ""
    for line in lines:
        candidate = f"{current}\n\n{line}" if current else line
        if len(candidate) > _LIST_CHUNK_SIZE:
            chunks.append(current)
            current = line
        else:
            current = candidate
    if current:
        chunks.append(current)

    for index, chunk in enumerate(chunks):
        heading = f"## {title}"
        if len(chunks) > 1:
            heading += f"\n-# Page {index + 1}/{len(chunks)}"
        view = detail_view(f"{heading}\n\n{chunk}", discord.Color.blue())
        if index == 0:
            await ctx.respond(view=view, ephemeral=True)
        else:
            await ctx.followup.send(view=view, ephemeral=True)
