"""Join/leave and message edit/delete logs, plus cases for moderation done outside
the bot, found through the audit log.

Channels: joins and leaves go to the join log, edits and deletes to the message log,
and audit-log cases and prunes to the moderation log.

A manual unban only gets its case from the audit log here. The moderation cog's
on_member_unban just syncs the database, so it isn't logged twice.
"""

import logging
import re
import time
from difflib import SequenceMatcher

import discord
from discord.ext import commands

from ..bot import DakarBot, DakarCog
from ..ui import LayoutView
from ..moderation.member import ModeratedMember
from ..moderation.models import ModerationAction, ModerationTarget

logger = logging.getLogger("dakarbot.logging")

# Punctuation is its own token, so "dude" and "dude," still match in a diff.
_TOKEN_RE = re.compile(r"\s+|\w+|[^\s\w]")
_DIFF_LIMIT = 4096
_BULK_DELETE_DESCRIPTION_LIMIT = 4000
_BULK_DELETE_FILE_LIMIT = 10


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text)


def _escape_diff_markers(text: str) -> str:
    return text.replace("~~", "\\~\\~").replace("__", "\\_\\_")


def _closes_style_marker(part: str) -> bool:
    return part.endswith("~~") or part.endswith("__")


def _opens_style_marker(part: str) -> bool:
    return part.startswith("~~") or part.startswith("__")


def word_diff(old: str, new: str, limit: int = _DIFF_LIMIT) -> str:
    """Word-level diff: added text underlined, removed struck through. Truncates
    between parts so markdown markers are never cut in half."""
    old_tokens = _tokenize(old)
    new_tokens = _tokenize(new)
    matcher = SequenceMatcher(a=old_tokens, b=new_tokens, autojunk=False)

    parts = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            parts.append(_escape_diff_markers("".join(old_tokens[i1:i2])))
            continue
        if tag in ("delete", "replace"):
            removed = _escape_diff_markers("".join(old_tokens[i1:i2]))
            if removed.strip():
                parts.append(f"~~{removed}~~")
        if tag in ("insert", "replace"):
            added = _escape_diff_markers("".join(new_tokens[j1:j2]))
            if added.strip():
                parts.append(f"__{added}__")

    # Discord fails to render ~~a~~__b__ when the markers touch, so a replace gets
    # a space between the removed and added text.
    spaced_parts = []
    for part in parts:
        if spaced_parts and _closes_style_marker(spaced_parts[-1]) and _opens_style_marker(part):
            spaced_parts.append(" ")
        spaced_parts.append(part)

    result = []
    total = 0
    for part in spaced_parts:
        if total + len(part) > limit:
            result.append("...")
            break
        result.append(part)
        total += len(part)
    return "".join(result)


class LoggingCog(DakarCog, name="Logging"):
    async def _send_to(
        self, guild: discord.Guild, channel_id, container: discord.ui.Container, **kwargs
    ) -> None:
        if not channel_id:
            return
        channel = guild.get_channel(channel_id)
        if channel is None:
            return
        try:
            await channel.send(view=LayoutView(container), **kwargs)
        except discord.HTTPException:
            logger.info("Failed to post log message to channel %s in guild %s", channel_id, guild.id)

    @staticmethod
    def _user_section(avatar_url: str, *texts: str) -> discord.ui.Section:
        """A Section pairing an avatar thumbnail with one or two lines of text —
        the shape every join/leave/edit/delete listener below needs."""
        return discord.ui.Section(
            *(discord.ui.TextDisplay(t) for t in texts), accessory=discord.ui.Thumbnail(url=avatar_url)
        )

    @staticmethod
    def _subtext(text: str) -> discord.ui.TextDisplay:
        return discord.ui.TextDisplay(f"-# {text}")

    # ---- join / leave ----

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        channel_id = await self.guild_settings.get_join_log_channel_id(member.guild.id)
        details = f"User ID: {member.id}\nCreated Account: {discord.utils.format_dt(member.created_at, 'R')}"
        section = self._user_section(
            member.display_avatar.url, f"**{member.display_name} joined this server**", details
        )
        container = discord.ui.Container(
            section, self._subtext(f"Members: {member.guild.member_count}"), color=discord.Color.green()
        )
        await self._send_to(member.guild, channel_id, container)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        channel_id = await self.guild_settings.get_join_log_channel_id(member.guild.id)
        details = f"User ID: {member.id}\nCreated Account: {discord.utils.format_dt(member.created_at, 'R')}"
        if member.joined_at:
            details += f"\nJoined: {discord.utils.format_dt(member.joined_at, 'R')}"
        section = self._user_section(
            member.display_avatar.url, f"**{member.display_name} left this server**", details
        )
        container = discord.ui.Container(
            section, self._subtext(f"Members: {member.guild.member_count}"), color=discord.Color.red()
        )
        await self._send_to(member.guild, channel_id, container)

    # ---- message edit ----

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message) -> None:
        # pycord only fires this when the old message was cached.
        if before.guild is None or before.author.bot or before.content == after.content:
            return
        channel_id = await self.guild_settings.get_message_log_channel_id(before.guild.id)
        if not channel_id:
            return

        section = self._user_section(
            before.author.display_avatar.url,
            f"**Message by {before.author.display_name} in #{before.channel.name} was edited**",
            word_diff(before.content, after.content),
        )
        container = discord.ui.Container(
            section, self._subtext(f"User ID: {before.author.id}"), color=discord.Color.orange()
        )
        await self._send_to(before.guild, channel_id, container)

    # ---- message delete (single) ----

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message) -> None:
        if message.guild is None or message.author.bot:
            return
        if message.id in self.bot.recently_deleted_message_ids:
            self.bot.recently_deleted_message_ids.discard(message.id)
            return

        channel_id = await self.guild_settings.get_message_log_channel_id(message.guild.id)
        if not channel_id:
            return

        if message.type is discord.MessageType.default:
            texts = [f"**Message by {message.author.display_name} in #{message.channel.name} was deleted**"]
            if message.content:
                texts.append(message.content[:4096])
            items = [self._user_section(message.author.display_avatar.url, *texts)]
        else:
            items = [discord.ui.TextDisplay("**A system message was deleted**")]

        files, missing = await self._attachments_to_files(message.attachments)
        footer = f"User ID: {message.author.id}"
        if missing:
            footer += f" | Missing Attachments: {missing}"
        items.append(self._subtext(footer))

        container = discord.ui.Container(*items, color=discord.Color.red())
        await self._send_to(message.guild, channel_id, container, files=files)

    # ---- message delete (automod) ----

    @commands.Cog.listener()
    async def on_automod_delete(self, message: discord.Message, reason: str) -> None:
        """Logs messages automod deleted, with the reason. on_message_delete skips
        anything the bot deleted itself."""
        if message.guild is None:
            return
        channel_id = await self.guild_settings.get_message_log_channel_id(message.guild.id)
        if not channel_id:
            return

        texts = [f"**Message by {message.author.display_name} in #{message.channel.name} was deleted**"]
        if message.content:
            texts.append(message.content[:4096])
        items = [self._user_section(message.author.display_avatar.url, *texts)]

        files, missing = await self._attachments_to_files(message.attachments)
        footer = f"Reason: {reason} · User ID: {message.author.id}"
        if missing:
            footer += f" | Missing Attachments: {missing}"
        items.append(self._subtext(footer))

        container = discord.ui.Container(*items, color=discord.Color.red())
        await self._send_to(message.guild, channel_id, container, files=files)

    @staticmethod
    async def _attachments_to_files(
        attachments: list[discord.Attachment], limit: int = _BULK_DELETE_FILE_LIMIT
    ) -> tuple[list[discord.File], int]:
        files: list[discord.File] = []
        missing = 0
        for attachment in attachments:
            if len(files) >= limit:
                break
            try:
                files.append(await attachment.to_file(spoiler=True))
            except discord.HTTPException:
                missing += 1
        return files, missing

    # ---- message delete (bulk) ----

    @commands.Cog.listener()
    async def on_bulk_message_delete(self, messages: list[discord.Message]) -> None:
        # Bot-initiated bulk deletes (e.g. /strike-purge) are logged too.
        if not messages or messages[0].guild is None:
            return
        guild = messages[0].guild
        channel_id = await self.guild_settings.get_message_log_channel_id(guild.id)
        if not channel_id:
            return

        lines = []
        total_len = 0
        truncated = False
        for msg in sorted(messages, key=lambda m: m.created_at):
            if not msg.content and not msg.attachments:
                continue
            attachments_note = f" [{len(msg.attachments)} files]" if msg.attachments else ""
            line = f"{msg.author.mention} ({msg.id}){attachments_note}: {msg.content}"
            if total_len + len(line) > _BULK_DELETE_DESCRIPTION_LIMIT:
                truncated = True
                break
            lines.append(line)
            total_len += len(line)

        if not lines:
            return

        channel = messages[0].channel
        items = [
            discord.ui.TextDisplay(f"**{len(messages)} messages were deleted in #{channel.name}**"),
            discord.ui.TextDisplay("\n".join(lines)),
        ]
        if truncated:
            items.append(self._subtext("Not all messages are shown, because there were too many."))
        container = discord.ui.Container(*items, color=discord.Color.red())

        all_attachments = [a for msg in messages for a in msg.attachments]
        files, _missing = await self._attachments_to_files(all_attachments)

        await self._send_to(guild, channel_id, container, files=files)

    # ---- audit log: manual moderation done outside the bot ----

    @commands.Cog.listener()
    async def on_audit_log_entry(self, entry: discord.AuditLogEntry) -> None:
        # pycord only fires this when the executor is cached, which the members
        # intent covers for anyone still in the server.
        if entry.user is None or entry.user.bot:
            return

        handler = {
            discord.AuditLogAction.ban: self._handle_ban,
            discord.AuditLogAction.unban: self._handle_unban,
            discord.AuditLogAction.kick: self._handle_kick,
            discord.AuditLogAction.member_role_update: self._handle_role_update,
            discord.AuditLogAction.member_update: self._handle_member_update,
            discord.AuditLogAction.member_prune: self._handle_prune,
        }.get(entry.action)
        if handler is not None:
            await handler(entry.guild, entry)

    async def _record(
        self, guild: discord.Guild, entry: discord.AuditLogEntry, action: ModerationAction, **extra
    ) -> None:
        """Records an action the audit log shows already happened, attributed to its
        real executor — shared by every audit-log handler below."""
        target: ModerationTarget = entry.target
        moderated = ModeratedMember(self.db, self.guild_settings, guild, target)
        await moderated.record(
            action, entry.reason or "No reason provided.", "Executed through Discord", entry.user.id, **extra
        )

    async def _handle_ban(self, guild: discord.Guild, entry: discord.AuditLogEntry) -> None:
        await self._record(guild, entry, ModerationAction.BAN)

    async def _handle_unban(self, guild: discord.Guild, entry: discord.AuditLogEntry) -> None:
        await self._record(guild, entry, ModerationAction.UNBAN)

    async def _handle_kick(self, guild: discord.Guild, entry: discord.AuditLogEntry) -> None:
        await self._record(guild, entry, ModerationAction.KICK)

    async def _handle_role_update(self, guild: discord.Guild, entry: discord.AuditLogEntry) -> None:
        muted_role_id = await self.guild_settings.get_muted_role_id(guild.id)
        if muted_role_id is None:
            return

        # In pycord's role-update diff, after.roles are the roles added and
        # before.roles the ones removed, not the full sets.
        added_ids = {r.id for r in (getattr(entry.after, "roles", None) or [])}
        removed_ids = {r.id for r in (getattr(entry.before, "roles", None) or [])}

        if muted_role_id in added_ids and muted_role_id not in removed_ids:
            await self._record(guild, entry, ModerationAction.MUTE)
        elif muted_role_id in removed_ids and muted_role_id not in added_ids:
            await self._record(guild, entry, ModerationAction.UNMUTE)

    async def _handle_member_update(self, guild: discord.Guild, entry: discord.AuditLogEntry) -> None:
        before_until = getattr(entry.before, "communication_disabled_until", None)
        after_until = getattr(entry.after, "communication_disabled_until", None)
        if before_until == after_until:
            return  # this member_update was about something else (nick, etc.)

        now = discord.utils.utcnow()
        if after_until is not None and after_until > now:
            duration = int((after_until - now).total_seconds())
            await self._record(guild, entry, ModerationAction.MUTE, expire_time=int(time.time()) + duration)
        elif before_until is not None and (after_until is None or after_until <= now):
            await self._record(guild, entry, ModerationAction.UNMUTE)

    async def _handle_prune(self, guild: discord.Guild, entry: discord.AuditLogEntry) -> None:
        channel_id = await self.guild_settings.get_log_channel_id(guild.id)
        if not channel_id:
            return
        container = discord.ui.Container(
            discord.ui.TextDisplay("**Members Pruned**"),
            discord.ui.TextDisplay(
                f"Days: {entry.extra.delete_member_days}\n"
                f"Removed: {entry.extra.members_removed}\n"
                f"New member count: {guild.member_count}"
            ),
            color=discord.Color.red(),
        )
        await self._send_to(guild, channel_id, container)


def setup(bot: DakarBot) -> None:
    bot.add_cog(LoggingCog(bot))
