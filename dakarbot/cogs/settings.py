"""/settings: per-server configuration. Invite overrides per channel live in the
guild's own settings blob.
"""

from typing import Awaitable, Callable, Optional

import discord

from ..bot import DakarBot, DakarCog
from ..moderation import muted_role
from ..guild_settings import DISABLED
from ..moderation.duration import format_duration, parse_duration_option
from ..moderation.models import Punishment, PunishmentAction
from ..permissions import can_post
from ..ui import LayoutView, format_list_or_inline

MANAGE_GUILD = discord.Permissions(manage_guild=True)


def _channel_or_disabled(channel_id: Optional[int]) -> str:
    return f"<#{channel_id}>" if channel_id else "Disabled"


def _cooldown_or_disabled(seconds: int) -> str:
    return format_duration(seconds) if seconds >= 0 else "Disabled"


def _threshold_or_disabled(value: int) -> str:
    return str(value) if value >= 0 else "Disabled"


def _describe_punishment(strikes: int, punishment: Punishment) -> str:
    text = f"At **{strikes}** strikes: **{punishment.action.value}**"
    if punishment.duration:
        text += f" for {format_duration(punishment.duration)}"
    return text


PUNISHMENT_CHOICES = [
    discord.OptionChoice(name="Ban", value="ban"),
    discord.OptionChoice(name="Kick", value="kick"),
    discord.OptionChoice(name="Mute", value="mute"),
    discord.OptionChoice(name="Softban", value="softban"),
    discord.OptionChoice(name="Remove punishment", value="none"),
]

INVITES_CHOICES = [
    discord.OptionChoice(name="Allowed", value="allowed"),
    discord.OptionChoice(name="Forbidden", value="forbidden"),
    discord.OptionChoice(name="Default (inherit server setting)", value="default"),
]


class SettingsCog(DakarCog, name="Settings"):
    async def _set_log_channel(
        self,
        ctx: discord.ApplicationContext,
        channel: Optional[discord.TextChannel],
        label: str,
        setter: Callable[[int, Optional[int]], Awaitable[None]],
    ) -> None:
        if channel is not None and not can_post(channel):
            await ctx.respond(
                f"I don't have permission to send messages in {channel.mention}.", ephemeral=True
            )
            return
        await setter(ctx.guild.id, channel.id if channel else None)
        await ctx.respond(f"{label} set to {channel.mention}." if channel else f"{label} disabled.")

    settings = discord.SlashCommandGroup(
        "settings", "Change the bot's settings for this server.", default_member_permissions=MANAGE_GUILD
    )

    @settings.command(name="overview", description="Show this server's current settings.")
    async def overview(self, ctx: discord.ApplicationContext) -> None:
        gs = self.guild_settings
        guild_id = ctx.guild.id

        muted_role_id = await gs.get_muted_role_id(guild_id)
        moderation_text = (
            "### Moderation\n"
            f"**Log channel:** {_channel_or_disabled(await gs.get_log_channel_id(guild_id))}\n"
            f"**Message log:** {_channel_or_disabled(await gs.get_message_log_channel_id(guild_id))}\n"
            f"**Join log:** {_channel_or_disabled(await gs.get_join_log_channel_id(guild_id))}\n"
            f"**Currency log:** {_channel_or_disabled(await gs.get_currency_log_channel_id(guild_id))}\n"
            f"**Muted role:** {f'<@&{muted_role_id}>' if muted_role_id else 'Disabled'}"
        )

        protected_role_ids = await gs.get_protected_role_ids(guild_id)
        protected_text = "### Protected Roles\n" + format_list_or_inline(
            [f"<@&{r}>" for r in protected_role_ids]
        )

        automod_text = (
            "### Automod\n"
            f"**Invites:** {'Allowed' if await gs.get_invites_allowed(guild_id) else 'Forbidden'}\n"
            f"**Link cooldown:** {_cooldown_or_disabled(await gs.get_link_cooldown(guild_id))}\n"
            f"**Attachment cooldown:** {_cooldown_or_disabled(await gs.get_attachment_cooldown(guild_id))}\n"
            f"**Caps filter:** {'Enabled' if await gs.get_caps_enabled(guild_id) else 'Disabled'}\n"
            f"**Spam threshold:** {_threshold_or_disabled(await gs.get_anti_spam(guild_id))}\n"
            f"**Similar messages threshold:** {_threshold_or_disabled(await gs.get_similar_messages(guild_id))}"
        )

        container = discord.ui.Container(
            discord.ui.TextDisplay(f"## {ctx.guild.name} Settings"),
            discord.ui.Separator(),
            discord.ui.TextDisplay(moderation_text),
            discord.ui.Separator(),
            discord.ui.TextDisplay(protected_text),
            discord.ui.Separator(),
            discord.ui.TextDisplay(automod_text),
            color=discord.Color.blue(),
        )
        await ctx.respond(view=LayoutView(container))

    @settings.command(name="log-channel", description="Set or turn off the moderation log channel.")
    async def log_channel(
        self,
        ctx: discord.ApplicationContext,
        channel: discord.Option(
            discord.TextChannel, description="Leave empty to turn it off", required=False, default=None
        ),
    ) -> None:
        await self._set_log_channel(ctx, channel, "Log channel", self.guild_settings.set_log_channel_id)

    @settings.command(name="message-log", description="Set or turn off the message edit/delete log channel.")
    async def message_log(
        self,
        ctx: discord.ApplicationContext,
        channel: discord.Option(
            discord.TextChannel, description="Leave empty to turn it off", required=False, default=None
        ),
    ) -> None:
        await self._set_log_channel(
            ctx, channel, "Message log channel", self.guild_settings.set_message_log_channel_id
        )

    @settings.command(name="join-log", description="Set or turn off the member join/leave log channel.")
    async def join_log(
        self,
        ctx: discord.ApplicationContext,
        channel: discord.Option(
            discord.TextChannel, description="Leave empty to turn it off", required=False, default=None
        ),
    ) -> None:
        await self._set_log_channel(
            ctx, channel, "Join log channel", self.guild_settings.set_join_log_channel_id
        )

    @settings.command(name="currency-log", description="Set or turn off the currency log channel.")
    async def currency_log(
        self,
        ctx: discord.ApplicationContext,
        channel: discord.Option(
            discord.TextChannel, description="Leave empty to turn it off", required=False, default=None
        ),
    ) -> None:
        await self._set_log_channel(
            ctx, channel, "Currency log channel", self.guild_settings.set_currency_log_channel_id
        )

    @settings.command(name="caps", description="Turn the caps filter on or off.")
    async def caps(
        self,
        ctx: discord.ApplicationContext,
        enabled: discord.Option(bool, description="Whether to delete messages that are mostly capitals"),
    ) -> None:
        await self.guild_settings.set_caps_enabled(ctx.guild.id, enabled)
        await ctx.respond(f"Caps filter {'enabled' if enabled else 'disabled'}.")

    @settings.command(name="spam", description="Set how many messages someone can send per minute.")
    async def spam(
        self,
        ctx: discord.ApplicationContext,
        value: discord.Option(
            int, description="Messages per minute before I step in; leave empty to turn it off", min_value=1, max_value=60,
            required=False, default=None,
        ),
    ) -> None:
        resolved = value if value is not None else -1
        await self.guild_settings.set_anti_spam(ctx.guild.id, resolved)
        await ctx.respond(
            f"Spam threshold set to {value} messages/minute." if value else "Spam detection disabled."
        )

    @settings.command(name="similar-messages", description="Set how often someone can send (almost) the same message.")
    async def similar_messages(
        self,
        ctx: discord.ApplicationContext,
        value: discord.Option(
            int, description="Similar messages before I step in; leave empty to turn it off", min_value=1, max_value=60,
            required=False, default=None,
        ),
    ) -> None:
        resolved = value if value is not None else -1
        await self.guild_settings.set_similar_messages(ctx.guild.id, resolved)
        await ctx.respond(
            f"Similar-messages threshold set to {value}."
            if value
            else "Similar-message detection disabled."
        )

    async def _set_cooldown(
        self, ctx: discord.ApplicationContext, text: Optional[str], label: str,
        setter: Callable[[int, int], Awaitable[None]],
    ) -> None:
        try:
            seconds = parse_duration_option(text)
        except ValueError as exc:
            await ctx.respond(str(exc), ephemeral=True)
            return
        await setter(ctx.guild.id, seconds if seconds is not None else DISABLED)
        await ctx.respond(f"{label} set to {format_duration(seconds)}." if seconds is not None else f"{label} disabled.")

    @settings.command(name="link-cool-down", description="Set how long someone has to wait between links.")
    async def link_cool_down(
        self,
        ctx: discord.ApplicationContext,
        cool_down: discord.Option(str, description="e.g. '10s', '1m'; leave empty to turn it off", required=False, default=None),
    ) -> None:
        await self._set_cooldown(ctx, cool_down, "Link cooldown", self.guild_settings.set_link_cooldown)

    @settings.command(name="attachment-cool-down", description="Set how long someone has to wait between attachments.")
    async def attachment_cool_down(
        self,
        ctx: discord.ApplicationContext,
        cool_down: discord.Option(str, description="e.g. '10s', '1m'; leave empty to turn it off", required=False, default=None),
    ) -> None:
        await self._set_cooldown(ctx, cool_down, "Attachment cooldown", self.guild_settings.set_attachment_cooldown)

    # ---- /settings punishments ----

    punishments = settings.create_subgroup("punishments", "Change what happens when someone gets strikes.")

    @punishments.command(name="show", description="Show the punishment ladder.")
    async def punishments_show(self, ctx: discord.ApplicationContext) -> None:
        ladder = await self.guild_settings.get_punishment_ladder(ctx.guild.id)
        if not ladder:
            await ctx.respond("There are no punishments set.")
            return
        lines = [_describe_punishment(strikes, p) for strikes, p in sorted(ladder.items())]
        container = discord.ui.Container(
            discord.ui.TextDisplay("## Punishment Ladder"),
            discord.ui.TextDisplay("\n".join(f"- {line}" for line in lines)),
            color=discord.Color.blue(),
        )
        await ctx.respond(view=LayoutView(container))

    @punishments.command(name="set", description="Set or remove the punishment for a number of strikes.")
    async def punishments_set(
        self,
        ctx: discord.ApplicationContext,
        strike_count: discord.Option(int, description="Strike count threshold", min_value=0),
        punishment: discord.Option(str, description="Punishment to apply", choices=PUNISHMENT_CHOICES),
        duration: discord.Option(
            str, description="e.g. '1d' (ban/mute only)", required=False, default=None
        ),
    ) -> None:
        if punishment == "none":
            removed = await self.guild_settings.remove_punishment(ctx.guild.id, strike_count)
            await ctx.respond(
                f"Removed the punishment at {strike_count} strikes."
                if removed
                else f"There was no punishment set at {strike_count} strikes."
            )
            return

        try:
            # Strict, so a typo can't turn a temporary ban into a permanent one.
            duration_seconds = parse_duration_option(duration)
        except ValueError as exc:
            await ctx.respond(str(exc), ephemeral=True)
            return
        entry = Punishment(action=PunishmentAction(punishment), duration=duration_seconds, count=strike_count)
        await self.guild_settings.set_punishment(ctx.guild.id, strike_count, entry)
        await ctx.respond(_describe_punishment(strike_count, entry))

    # ---- /settings protected-roles ----

    protected_roles = settings.create_subgroup("protected-roles", "Manage roles that can't be moderated.")

    @protected_roles.command(name="add", description="Make sure a role can't be moderated.")
    async def protected_roles_add(
        self, ctx: discord.ApplicationContext, role: discord.Option(discord.Role, description="Role to protect")
    ) -> None:
        added = await self.guild_settings.add_protected_role(ctx.guild.id, role.id)
        if added:
            await ctx.respond(f"{role.mention} is now protected.")
        else:
            await ctx.respond(f"{role.mention} is already protected.", ephemeral=True)

    @protected_roles.command(name="remove", description="Let a protected role be moderated again.")
    async def protected_roles_remove(
        self, ctx: discord.ApplicationContext, role: discord.Option(discord.Role, description="Role to unprotect")
    ) -> None:
        removed = await self.guild_settings.remove_protected_role(ctx.guild.id, role.id)
        if removed:
            await ctx.respond(f"{role.mention} isn't protected anymore.")
        else:
            await ctx.respond(f"{role.mention} isn't protected.", ephemeral=True)

    @protected_roles.command(name="list", description="List protected roles.")
    async def protected_roles_list(self, ctx: discord.ApplicationContext) -> None:
        role_ids = await self.guild_settings.get_protected_role_ids(ctx.guild.id)
        valid_ids: set[int] = set()
        mentions = []
        for role_id in role_ids:
            role = ctx.guild.get_role(role_id)
            if role is not None:
                valid_ids.add(role_id)
                mentions.append(role.mention)
        if valid_ids != role_ids:
            # Self-heal: drop role ids that no longer resolve in the guild.
            await self.guild_settings.set_protected_role_ids(ctx.guild.id, valid_ids)
        if not mentions:
            await ctx.respond("There are no protected roles.")
            return
        await ctx.respond("**Protected roles:**\n" + format_list_or_inline(mentions))

    # ---- /settings muted-role ----

    muted_role_group = settings.create_subgroup("muted-role", "Change the role that's used for long or permanent mutes.")

    async def _apply_muted_role(self, ctx: discord.ApplicationContext, role: discord.Role) -> bool:
        """Replies with the error and returns False if the role can't be used."""
        old_id = await self.guild_settings.get_muted_role_id(ctx.guild.id)
        try:
            muted_role.check_can_apply(ctx.guild, role, ctx.guild.get_role(old_id) if old_id else None)
        except muted_role.MutedRoleError as exc:
            await ctx.respond(str(exc), ephemeral=True)
            return False
        await ctx.defer()
        await muted_role.apply(self.db, self.guild_settings, ctx.guild, role)
        return True

    @muted_role_group.command(name="create", description="Create and set a new muted role.")
    async def muted_role_create(self, ctx: discord.ApplicationContext) -> None:
        role = await ctx.guild.create_role(name="Muted", hoist=False, reason="Muted role setup")
        if await self._apply_muted_role(ctx, role):
            await ctx.respond(f"Created and set the muted role to {role.mention}.")

    @muted_role_group.command(name="set", description="Use an existing role as the muted role.")
    async def muted_role_set(
        self, ctx: discord.ApplicationContext, role: discord.Option(discord.Role, description="Role to use")
    ) -> None:
        if await self._apply_muted_role(ctx, role):
            await ctx.respond(f"Muted role set to {role.mention}.")

    @muted_role_group.command(name="disable", description="Turn off the muted role.")
    async def muted_role_disable(self, ctx: discord.ApplicationContext) -> None:
        await self.guild_settings.set_muted_role_id(ctx.guild.id, None)
        await ctx.respond("The muted role is turned off. People who are muted with it right now will stay muted.")

    # ---- /settings invites ----

    invites = settings.create_subgroup("invites", "Choose if invite links are allowed.")

    @invites.command(name="show", description="Show if invite links are allowed.")
    async def invites_show(
        self,
        ctx: discord.ApplicationContext,
        channel: discord.Option(
            discord.TextChannel, description="Check a specific channel's override", required=False, default=None
        ),
    ) -> None:
        guild_default = await self.guild_settings.get_invites_allowed(ctx.guild.id)
        if channel is not None:
            override = await self.guild_settings.get_channel_invites_override(ctx.guild.id, channel.id)
            effective = override if override is not None else guild_default
            source = "channel override" if override is not None else "server default"
            await ctx.respond(
                f"Invites are **{'allowed' if effective else 'forbidden'}** in {channel.mention} ({source})."
            )
        else:
            await ctx.respond(f"Invites are **{'allowed' if guild_default else 'forbidden'}** by default.")

    @invites.command(name="set", description="Allow or forbid invite links, in the whole server or in one channel.")
    async def invites_set(
        self,
        ctx: discord.ApplicationContext,
        invites: discord.Option(str, description="Policy", choices=INVITES_CHOICES),
        channel: discord.Option(
            discord.TextChannel, description="Leave empty to set the server default", required=False, default=None
        ),
    ) -> None:
        if invites == "default" and channel is None:
            await ctx.respond("You can only use `default` for a channel.", ephemeral=True)
            return

        if channel is not None:
            value = None if invites == "default" else (invites == "allowed")
            await self.guild_settings.set_channel_invites_override(ctx.guild.id, channel.id, value)
            if value is None:
                await ctx.respond(f"{channel.mention} now uses the server default for invites.")
            else:
                await ctx.respond(f"Invites are now **{'allowed' if value else 'forbidden'}** in {channel.mention}.")
        else:
            allowed = invites == "allowed"
            await self.guild_settings.set_invites_allowed(ctx.guild.id, allowed)
            await ctx.respond(f"Invites are now **{'allowed' if allowed else 'forbidden'}** by default.")


def setup(bot: DakarBot) -> None:
    bot.add_cog(SettingsCog(bot))
