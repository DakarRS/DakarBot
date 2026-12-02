"""Runs automod and auto-responses on every message, and content checks again on edits.
The filters themselves are managed by the bad_words and auto_responses cogs."""
import discord
from discord.ext import commands, tasks

from ..bot import DakarBot, DakarCog
from ..error_reporting import restart_crashed_loop
from ..filtering import checks, tracking


class FilteringCog(DakarCog, name="Filtering"):
    def __init__(self, bot: DakarBot) -> None:
        super().__init__(bot)
        self._cleanup_cooldowns.start()

    def cog_unload(self) -> None:
        self._cleanup_cooldowns.cancel()

    @tasks.loop(seconds=5)
    async def _cleanup_cooldowns(self) -> None:
        tracking.cleanup_stale()

    @_cleanup_cooldowns.error
    async def _cleanup_cooldowns_error(self, error: BaseException) -> None:
        restart_crashed_loop(self._cleanup_cooldowns, error)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if self.bot.db is None or self.bot.guild_settings is None:
            return
        await checks.check_message(self.bot, self.db, self.guild_settings, message)
        await checks.check_auto_response(self.db, message)

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message) -> None:
        if self.bot.db is None or self.bot.guild_settings is None:
            return
        await checks.check_message_edit(self.bot, self.db, self.guild_settings, after)


def setup(bot: DakarBot) -> None:
    bot.add_cog(FilteringCog(bot))
