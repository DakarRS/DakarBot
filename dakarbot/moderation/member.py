"""ModeratedMember: performs bans, kicks, mutes and strikes, and records the cases."""
from __future__ import annotations

import datetime
import logging
import time
from typing import TYPE_CHECKING, Optional

import discord

from ..db import Database
from .display import build_case_view
from .duration import format_duration
from .models import (
    BAN_MESSAGE_DELETE_LIMIT,
    DEFAULT_DELETE_MESSAGE_SECONDS,
    TIMEOUT_LIMIT,
    Moderation,
    ModerationAction,
    ModerationTarget,
    Punishment,
    PunishmentAction,
    create,
    disable_active,
    find_punishment,
    get_strike_sum,
)

if TYPE_CHECKING:
    from ..guild_settings import GuildSettings  # imports models, so only for hints

logger = logging.getLogger("dakarbot.moderation")


class ModeratedMember:
    def __init__(
        self,
        db: Database,
        guild_settings: GuildSettings,
        guild: discord.Guild,
        user: ModerationTarget,
        member: Optional[discord.Member] = None,
    ):
        self.db = db
        self.guild_settings = guild_settings
        self.guild = guild
        self.user = user
        # None when the user isn't in the guild, e.g. when banning someone who left.
        if member is not None:
            self.member = member
        elif isinstance(user, discord.Member):
            self.member = user
        else:
            self.member = guild.get_member(user.id)

    async def get_strike_sum(self) -> int:
        return await get_strike_sum(self.db, self.guild.id, self.user.id)

    @staticmethod
    def _shorten_reason(reason: str) -> str:
        # Discord's audit log reason limit is 512.
        return reason[:500] + ("..." if len(reason) > 500 else "")

    async def _dm(self, verb: str, reason: str, duration: Optional[int], preposition: str) -> None:
        message = f"You have been {verb} {preposition} **{self.guild.name}**"
        if duration:
            message += f" for {format_duration(duration)}"
        message += f" | {reason}"
        try:
            await self.user.send(message)
        except discord.HTTPException:
            pass  # DMs are best-effort; never block the moderation action on failure

    # An unban or unmute ends the active ban or mute it reverses.
    _OPPOSITE_ACTION = {
        ModerationAction.UNBAN: ModerationAction.BAN,
        ModerationAction.UNMUTE: ModerationAction.MUTE,
    }

    async def record(
        self,
        action: ModerationAction,
        reason: str,
        comment: Optional[str],
        moderator_id: Optional[int],
        value: int = 0,
        expire_time: Optional[int] = None,
    ) -> Moderation:
        """Saves the case and posts it to the log channel, without touching Discord
        otherwise. The logging cog uses it for actions taken outside the bot."""
        opposite = self._OPPOSITE_ACTION.get(action)
        if opposite is not None:
            await disable_active(self.db, self.guild.id, self.user.id, opposite)

        moderation = Moderation(
            id=None,
            guild_id=self.guild.id,
            user_id=self.user.id,
            action=action,
            created=int(time.time()),
            value=value,
            expire_time=expire_time,
            reason=reason or "No reason provided.",
            comment=comment,
            moderator=moderator_id,
            active=True,
        )
        moderation = await create(self.db, moderation)
        await self._log_case(moderation)
        return moderation

    async def _log_case(self, moderation: Moderation) -> None:
        log_channel_id = await self.guild_settings.get_log_channel_id(self.guild.id)
        if not log_channel_id:
            return
        channel = self.guild.get_channel(log_channel_id)
        if channel is None:
            return
        try:
            await channel.send(view=build_case_view(moderation))
        except discord.HTTPException:
            logger.info("Failed to post case #%s to log channel in guild %s", moderation.id, self.guild.id)

    async def strike(
        self, reason: str, comment: Optional[str], moderator_id: Optional[int], amount: int = 1
    ) -> Moderation:
        await self._dm("striked", reason, None, "in")
        moderation = await self.record(ModerationAction.STRIKE, reason, comment, moderator_id, value=amount)

        total = await self.get_strike_sum()
        ladder = await self.guild_settings.get_punishment_ladder(self.guild.id)
        punishment = find_punishment(ladder, total)
        if punishment:
            await self.execute_punishment(punishment, f"Reaching {total} strikes")

        return moderation

    async def pardon(
        self, reason: str, comment: Optional[str], moderator_id: Optional[int], amount: int = 1
    ) -> Moderation:
        message = f"{amount} strikes have been pardoned in **{self.guild.name}** | {reason}"
        try:
            await self.user.send(message)
        except discord.HTTPException:
            pass
        return await self.record(ModerationAction.PARDON, reason, comment, moderator_id, value=-amount)

    async def ban(
        self,
        reason: str,
        comment: Optional[str],
        moderator_id: Optional[int],
        duration: Optional[int] = None,
        delete_message_seconds: int = DEFAULT_DELETE_MESSAGE_SECONDS,
    ) -> Moderation:
        delete_message_seconds = min(delete_message_seconds, BAN_MESSAGE_DELETE_LIMIT)
        await self._dm("banned", reason, duration, "from")
        await self.guild.ban(
            self.user,
            reason=self._shorten_reason(reason),
            delete_message_seconds=delete_message_seconds,
        )
        expire_time = int(time.time()) + duration if duration else None
        return await self.record(ModerationAction.BAN, reason, comment, moderator_id, expire_time=expire_time)

    async def unban(self, reason: str, comment: Optional[str], moderator_id: Optional[int]) -> Moderation:
        # record() deactivates the active ban row itself (see _OPPOSITE_ACTION).
        try:
            await self.guild.unban(self.user, reason=self._shorten_reason(reason))
        except discord.NotFound:
            pass  # already unbanned in Discord; DB just had a stale active row
        return await self.record(ModerationAction.UNBAN, reason, comment, moderator_id)

    async def softban(
        self,
        reason: str,
        comment: Optional[str],
        moderator_id: Optional[int],
        delete_message_seconds: int = DEFAULT_DELETE_MESSAGE_SECONDS,
    ) -> Moderation:
        delete_message_seconds = min(delete_message_seconds, BAN_MESSAGE_DELETE_LIMIT)
        await self._dm("softbanned", reason, None, "from")
        await self.guild.ban(
            self.user,
            reason=self._shorten_reason(reason),
            delete_message_seconds=delete_message_seconds,
        )
        # A softban isn't a ban case, so this skips unban() and its unban case.
        await self.guild.unban(self.user, reason="softban")
        return await self.record(ModerationAction.SOFTBAN, reason, comment, moderator_id)

    async def kick(
        self, reason: str, comment: Optional[str], moderator_id: Optional[int]
    ) -> Optional[Moderation]:
        if self.member is None:
            return None  # can't kick someone who isn't in the server
        await self._dm("kicked", reason, None, "from")
        await self.member.kick(reason=self._shorten_reason(reason))
        return await self.record(ModerationAction.KICK, reason, comment, moderator_id)

    async def mute(
        self,
        reason: str,
        comment: Optional[str],
        moderator_id: Optional[int],
        duration: Optional[int] = None,
    ) -> Optional[Moderation]:
        use_timeout = bool(duration) and duration <= TIMEOUT_LIMIT
        muted_role = None
        if self.member is not None and not use_timeout:
            # Checked before the DM, so nobody is told they're muted when they can't be.
            muted_role_id = await self.guild_settings.get_muted_role_id(self.guild.id)
            muted_role = self.guild.get_role(muted_role_id) if muted_role_id else None
            if muted_role is None:
                logger.info(
                    "Guild %s: can't mute %s, no valid muted role is configured",
                    self.guild.id,
                    self.user.id,
                )
                return None

        await self._dm("muted", reason, duration, "in")
        if self.member is not None:
            if use_timeout:
                until = discord.utils.utcnow() + datetime.timedelta(seconds=duration)
                await self.member.timeout(until, reason=self._shorten_reason(reason))
            else:
                await self.member.add_roles(muted_role, reason=self._shorten_reason(reason))

        expire_time = int(time.time()) + duration if duration else None
        return await self.record(ModerationAction.MUTE, reason, comment, moderator_id, expire_time=expire_time)

    async def unmute(self, reason: str, comment: Optional[str], moderator_id: Optional[int]) -> Moderation:
        if self.member is not None:
            muted_role_id = await self.guild_settings.get_muted_role_id(self.guild.id)
            muted_role = self.guild.get_role(muted_role_id) if muted_role_id else None
            if muted_role is not None and muted_role in self.member.roles:
                await self.member.remove_roles(muted_role, reason=self._shorten_reason(reason))
            # Cases don't record whether a role or a timeout was used, so clear both.
            await self.member.timeout(None, reason=self._shorten_reason(reason))

        # record() deactivates the active mute row itself (see _OPPOSITE_ACTION).
        return await self.record(ModerationAction.UNMUTE, reason, comment, moderator_id)

    async def execute_punishment(
        self, punishment: Punishment, reason: str, comment: Optional[str] = None
    ) -> None:
        bot_member = self.guild.me
        moderator_id = bot_member.id if bot_member else None

        if punishment.action is PunishmentAction.STRIKE:
            await self.strike(reason, comment, moderator_id, amount=punishment.count or 1)
        elif punishment.action is PunishmentAction.MUTE:
            await self.mute(reason, comment, moderator_id, duration=punishment.duration)
        elif punishment.action is PunishmentAction.SOFTBAN:
            await self.softban(reason, comment, moderator_id)
        elif punishment.action is PunishmentAction.BAN:
            await self.ban(reason, comment, moderator_id, duration=punishment.duration)
        elif punishment.action is PunishmentAction.KICK:
            await self.kick(reason, comment, moderator_id)


async def is_moderateable(
    guild: discord.Guild, guild_settings: GuildSettings, target: ModerationTarget
) -> bool:
    """Whether the bot can act on the target: its top role must be higher and the
    target can't hold a protected role. Non-members are always fine."""
    if not isinstance(target, discord.Member):
        return True
    bot_member = guild.me
    if bot_member is None or bot_member.top_role <= target.top_role:
        return False
    protected_role_ids = await guild_settings.get_protected_role_ids(guild.id)
    if protected_role_ids and any(role.id in protected_role_ids for role in target.roles):
        return False
    return True


def is_moderateable_by(moderator: discord.Member, target: ModerationTarget) -> bool:
    """Whether `moderator` outranks the target. Also stops moderating yourself."""
    if not isinstance(target, discord.Member):
        return True
    return moderator.top_role > target.top_role
