"""/server, /id, /role and /purge.

No `from __future__ import annotations`: pycord reads discord.Option(...) off the raw
annotations.
"""
import datetime
from typing import Optional

import discord

from ..bot import DakarBot, DakarCog
from ..filtering.triggers import FilterError, parse_regex_literal
from ..ui import LayoutView, format_list_or_inline
from ._guild_summary import guild_icon_container

VIEW_AUDIT_LOG_PERMS = discord.Permissions(view_audit_log=True)
MANAGE_MESSAGES_PERMS = discord.Permissions(manage_messages=True)

# Discord won't bulk-delete messages older than 14 days.
PURGE_MAX_AGE_SECONDS = 14 * 24 * 3600


class GuildCog(DakarCog, name="Guild"):
    @discord.slash_command(
        name="server", description="Show information about this server.",
        default_member_permissions=VIEW_AUDIT_LOG_PERMS,
    )
    async def server(self, ctx: discord.ApplicationContext) -> None:
        guild = ctx.guild
        owner = guild.owner or await guild.fetch_member(guild.owner_id)

        lines = []
        if guild.description:
            lines.append(f"**Description:** {guild.description}")
        lines += [
            f"**Owner:** {owner.mention}",
            f"**Owner ID:** {owner.id}",
            f"**Created:** <t:{int(guild.created_at.timestamp())}:F>",
            f"**Guild ID:** {guild.id}",
        ]
        stats_lines = [
            f"**Members:** {guild.member_count}",
            f"**Member Limit:** {guild.max_members}",
            f"**Verified:** {'Yes' if 'VERIFIED' in guild.features else 'No'}",
            f"**Partnered:** {'Yes' if 'PARTNERED' in guild.features else 'No'}",
            f"**Premium Tier:** {guild.premium_tier}",
        ]
        features_text = "**Features:**\n" + format_list_or_inline(sorted(guild.features))

        heading = discord.ui.TextDisplay(f"## {guild.name}")
        if guild.icon:
            top = discord.ui.Section(heading, accessory=discord.ui.Thumbnail(url=guild.icon.url))
        else:
            top = heading
        container = discord.ui.Container(
            top,
            discord.ui.TextDisplay("\n".join(lines)),
            discord.ui.Separator(),
            discord.ui.TextDisplay("\n".join(stats_lines)),
            discord.ui.Separator(),
            discord.ui.TextDisplay(features_text),
            color=discord.Color.red(),
        )
        if not guild.icon:
            await ctx.respond(view=LayoutView(container))
            return

        icon_button = discord.ui.Button(label="Icon", style=discord.ButtonStyle.secondary)

        async def show_icon(interaction: discord.Interaction) -> None:
            await interaction.response.send_message(view=LayoutView(guild_icon_container(guild)))

        icon_button.callback = show_icon
        await ctx.respond(view=LayoutView(container, discord.ui.ActionRow(icon_button), timeout=180))

    @discord.slash_command(
        name="role", description="Show information about a role.", default_member_permissions=VIEW_AUDIT_LOG_PERMS
    )
    async def role(
        self, ctx: discord.ApplicationContext, role: discord.Option(discord.Role, description="The role to view")
    ) -> None:
        if role.permissions.administrator:
            permissions_text = "Administrator"
        else:
            granted = [name.replace("_", " ").title() for name, value in role.permissions if value]
            permissions_text = format_list_or_inline(granted)

        lines = [
            f"**Created:** <t:{int(role.created_at.timestamp())}:F>",
            f"**Managed:** {'Yes' if role.managed else 'No'}",
            f"**Hoisted:** {'Yes' if role.hoist else 'No'}",
            f"**Color:** {str(role.color)}",
        ]
        container = discord.ui.Container(
            discord.ui.TextDisplay(f"## {role.name}"),
            discord.ui.TextDisplay("\n".join(lines)),
            discord.ui.Separator(),
            discord.ui.TextDisplay(f"**Permissions:**\n{permissions_text}"),
            color=role.color if role.color.value else discord.Color.default(),
        )
        await ctx.respond(view=LayoutView(container))

    @discord.slash_command(
        name="id", description="Search for users in the member and ban list.",
        default_member_permissions=VIEW_AUDIT_LOG_PERMS,
    )
    async def id_search(
        self,
        ctx: discord.ApplicationContext,
        query: discord.Option(str, description="Username to search for", min_length=2, max_length=37),
    ) -> None:
        await ctx.defer()

        members = await ctx.guild.query_members(query=query, limit=25)
        lower_query = query.lower()

        matched_bans = []
        async for ban_entry in ctx.guild.bans(limit=None):
            names = [n for n in (ban_entry.user.name, ban_entry.user.global_name) if n]
            if any(lower_query in name.lower() for name in names):
                matched_bans.append(ban_entry.user)
                if len(matched_bans) >= 25:
                    break

        if not members and not matched_bans:
            await ctx.respond("No users found.")
            return

        lines = [f"{discord.utils.escape_markdown(m.display_name)}: {m.id}" for m in members]
        lines += [f"{discord.utils.escape_markdown(u.display_name)}: {u.id}" for u in matched_bans]

        container = discord.ui.Container(
            discord.ui.TextDisplay(f"## {len(lines)} results for '{query}'"),
            discord.ui.TextDisplay("\n".join(lines)),
            color=discord.Color.green(),
        )
        await ctx.respond(view=LayoutView(container))

    @discord.slash_command(
        name="purge", description="Bulk delete messages matching a filter.",
        default_member_permissions=MANAGE_MESSAGES_PERMS,
    )
    async def purge(
        self,
        ctx: discord.ApplicationContext,
        content: discord.Option(str, description="Only delete messages including this string", required=False, default=None),
        author: discord.Option(discord.User, description="Only delete messages sent by this user", required=False, default=None),
        regex: discord.Option(str, description="Only delete messages matching this regex, e.g. '/foo/i'", required=False, default=None),
        limit: discord.Option(
            int, description="Test filters against the last x messages (default: 100)",
            required=False, default=100, min_value=1, max_value=1000,
        ),
    ) -> None:
        await ctx.defer(ephemeral=True)

        compiled_regex = None
        if regex:
            try:
                compiled_regex = parse_regex_literal(regex)[2]
            except FilterError as exc:
                await ctx.respond(str(exc), ephemeral=True)
                return

        cutoff = discord.utils.utcnow() - datetime.timedelta(seconds=PURGE_MAX_AGE_SECONDS)
        lowered_content = content.lower() if content else None

        def matches(message: discord.Message) -> bool:
            if message.created_at < cutoff:
                return False
            if lowered_content and lowered_content not in message.content.lower():
                return False
            if author and message.author.id != author.id:
                return False
            if compiled_regex and not compiled_regex.search(message.content):
                return False
            return True

        to_delete = [msg async for msg in ctx.channel.history(limit=limit) if matches(msg)]
        if not to_delete:
            await ctx.respond("No messages matched your filters.", ephemeral=True)
            return

        await ctx.channel.delete_messages(to_delete)
        await self._log_purge(ctx, len(to_delete), limit, content, author, regex)
        await ctx.respond(f"Deleted {len(to_delete)} messages.", ephemeral=True)

    async def _log_purge(
        self,
        ctx: discord.ApplicationContext,
        count: int,
        limit: int,
        content: Optional[str],
        author: Optional[discord.User],
        regex: Optional[str],
    ) -> None:
        log_channel_id = await self.guild_settings.get_log_channel_id(ctx.guild.id)
        if not log_channel_id:
            return
        channel = ctx.guild.get_channel(log_channel_id)
        if channel is None:
            return

        lines = [
            f"**Moderator ID:** {ctx.author.id}",
            f"**Tested messages:** {limit}",
            "",
            "**Filters:**",
            f"**Channel:** {ctx.channel.mention}",
        ]
        if content:
            lines.append(f"**Content:** {content}")
        if author:
            lines.append(f"**User:** {author.mention}")
        if regex:
            lines.append(f"**Regex:** `{regex}`")

        container = discord.ui.Container(
            discord.ui.TextDisplay(f"**{ctx.author.display_name} purged {count} messages**"),
            discord.ui.TextDisplay("\n".join(lines)),
            color=discord.Color.red(),
        )
        try:
            await channel.send(view=LayoutView(container))
        except discord.HTTPException:
            pass


def setup(bot: DakarBot) -> None:
    bot.add_cog(GuildCog(bot))
