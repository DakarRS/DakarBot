"""/lock and /unlock: stop @everyone from posting in channels, and undo it.

The picker is Discord's channel select, which can't filter to channels that are
(un)lockable, so locking or unlocking a channel with nothing to change does nothing.

No `from __future__ import annotations`: pycord reads discord.Option(...) off the raw
annotations.
"""
from typing import Optional

import discord

from ..bot import DakarBot, DakarCog
from ..channel_settings import ChannelSettings

MANAGE_CHANNELS_PERMS = discord.Permissions(manage_channels=True)

CHANNEL_LOCK_PERMISSIONS = (
    "send_messages",
    "add_reactions",
    "send_messages_in_threads",
    "create_public_threads",
    "create_private_threads",
)

LOCKABLE_CHANNEL_TYPES = (
    discord.ChannelType.text,
    discord.ChannelType.voice,
    discord.ChannelType.news,
    discord.ChannelType.news_thread,
    discord.ChannelType.public_thread,
    discord.ChannelType.private_thread,
    discord.ChannelType.forum,
)

_LOCK_STRINGS = {
    "action": "locked",
    "modal_title": "Lock channels",
    "channels_description": "Select which channels you want to lock",
    "message_description": "Optional message to send in the locked channels",
    "no_channels": "There are no channels to lock.",
    "success": "Successfully locked channels: ",
}
_UNLOCK_STRINGS = {
    "action": "unlocked",
    "modal_title": "Unlock channels",
    "channels_description": "Select which channels you want to unlock",
    "message_description": "Optional message to send in the unlocked channels",
    "no_channels": "There are no locked channels.",
    "success": "Successfully unlocked channels: ",
}


def _is_lockable(channel: discord.abc.GuildChannel) -> bool:
    if channel.type not in LOCKABLE_CHANNEL_TYPES:
        return False
    everyone_perms = channel.permissions_for(channel.guild.default_role)
    if not everyone_perms.view_channel:
        return False
    return any(getattr(everyone_perms, perm) for perm in CHANNEL_LOCK_PERMISSIONS)


async def _lock_channel(
    channel_settings: ChannelSettings, channel: discord.abc.GuildChannel, everyone: discord.Role, message: Optional[str]
) -> bool:
    """Denies @everyone's lock permissions here, saving their previous state for
    /unlock. False if there was nothing to deny."""
    everyone_perms = channel.permissions_for(everyone)
    overwrite = channel.overwrites_for(everyone)

    lock_state: dict[str, Optional[bool]] = {}
    for perm in CHANNEL_LOCK_PERMISSIONS:
        if not getattr(everyone_perms, perm):
            continue
        lock_state[perm] = True if getattr(overwrite, perm) is True else None
        setattr(overwrite, perm, False)

    if not lock_state:
        return False

    await channel.set_permissions(everyone, overwrite=overwrite, reason="Channel locked")
    await channel_settings.set_lock(channel.guild.id, channel.id, lock_state)

    text = "**This channel has been locked**"
    if message:
        text += f"\n{message}"
    text += "\n-# You are not muted, this channel is locked for everyone. Please don't DM people."
    try:
        await channel.send(text)
    except discord.HTTPException:
        pass
    return True


async def _unlock_channel(
    channel_settings: ChannelSettings, channel: discord.abc.GuildChannel, everyone: discord.Role, message: Optional[str]
) -> bool:
    """Restores whatever /lock saved for this channel. Returns False (no-op) if
    there's no saved lock state at all (never locked, or already unlocked)."""
    lock_state = await channel_settings.get_lock(channel.id)
    if not lock_state:
        return False

    overwrite = channel.overwrites_for(everyone)
    for perm, value in lock_state.items():
        setattr(overwrite, perm, value)
    await channel.set_permissions(everyone, overwrite=overwrite, reason="Channel unlocked")
    await channel_settings.set_lock(channel.guild.id, channel.id, {})

    text = "**This channel has been unlocked**"
    if message:
        text += f"\n{message}"
    try:
        await channel.send(text)
    except discord.HTTPException:
        pass
    return True


class ChannelActionModal(discord.ui.DesignerModal):
    def __init__(
        self,
        cog: "LockCog",
        action: str,
        everyone: discord.Role,
        is_global: bool,
        global_channels: Optional[list[discord.abc.GuildChannel]],
    ):
        self.cog = cog
        self.action = action
        self.everyone = everyone
        self.is_global = is_global
        self.global_channels = global_channels
        strings = _LOCK_STRINGS if action == "lock" else _UNLOCK_STRINGS

        self.channel_select: Optional[discord.ui.Select] = None
        items = []
        if not is_global:
            self.channel_select = discord.ui.ChannelSelect(
                min_values=1, max_values=25, channel_types=list(LOCKABLE_CHANNEL_TYPES)
            )
            items.append(
                discord.ui.Label(
                    label="Channels", description=strings["channels_description"], item=self.channel_select
                )
            )

        self.message_input = discord.ui.InputText(
            style=discord.InputTextStyle.long, required=False, max_length=4000
        )
        items.append(
            discord.ui.Label(
                label=f"{action.title()} message", description=strings["message_description"], item=self.message_input
            )
        )

        super().__init__(*items, title=strings["modal_title"])

    async def callback(self, interaction: discord.Interaction) -> None:
        await interaction.response.defer(ephemeral=True)
        strings = _LOCK_STRINGS if self.action == "lock" else _UNLOCK_STRINGS
        channels = self.global_channels if self.is_global else list(self.channel_select.values)
        message = self.message_input.value or None
        perform = _lock_channel if self.action == "lock" else _unlock_channel

        acted = []
        for channel in channels:
            if await perform(self.cog.channel_settings, channel, self.everyone, message):
                acted.append(channel)

        if not acted:
            await interaction.followup.send(strings["no_channels"], ephemeral=True)
            return
        await interaction.followup.send(
            strings["success"] + ", ".join(c.mention for c in acted), ephemeral=True
        )


class LockCog(DakarCog, name="Lock"):
    @discord.slash_command(
        name="lock", description="Stop users from sending messages and adding reactions in one or more channels.",
        default_member_permissions=MANAGE_CHANNELS_PERMS,
    )
    async def lock(
        self,
        ctx: discord.ApplicationContext,
        global_: discord.Option(bool, description="Lock all lockable channels", name="global", required=False, default=False),
    ) -> None:
        channels = None
        if global_:
            channels = [c for c in ctx.guild.channels if _is_lockable(c)]
            if not channels:
                await ctx.respond(_LOCK_STRINGS["no_channels"], ephemeral=True)
                return
        await ctx.send_modal(ChannelActionModal(self, "lock", ctx.guild.default_role, global_, channels))

    @discord.slash_command(
        name="unlock", description="Unlock locked channels.", default_member_permissions=MANAGE_CHANNELS_PERMS
    )
    async def unlock(
        self,
        ctx: discord.ApplicationContext,
        global_: discord.Option(bool, description="Unlock all locked channels", name="global", required=False, default=False),
    ) -> None:
        channels = None
        if global_:
            locked_ids = await self.channel_settings.get_locked_channel_ids(ctx.guild.id)
            channels = [c for c in (ctx.guild.get_channel(cid) for cid in locked_ids) if c is not None]
            if not channels:
                await ctx.respond(_UNLOCK_STRINGS["no_channels"], ephemeral=True)
                return
        await ctx.send_modal(ChannelActionModal(self, "unlock", ctx.guild.default_role, global_, channels))


def setup(bot: DakarBot) -> None:
    bot.add_cog(LockCog(bot))
