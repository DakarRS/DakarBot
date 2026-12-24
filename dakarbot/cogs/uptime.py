"""Checks the websites in DAKARBOT_UPTIME_URLS every minute. Every failed check is
posted; the channel itself records whether a website was down, so it says when it is back."""
import asyncio
import logging

import aiohttp
import discord
from discord.ext import tasks

from .. import settings
from ..bot import DakarBot, DakarCog
from ..error_reporting import restart_crashed_loop

logger = logging.getLogger("dakarbot.uptime")

TIMEOUT = aiohttp.ClientTimeout(total=15)
DOWN = "🔴"
UP = "✅"


def is_down_report(message: str, url: str) -> bool:
    """Whether the bot's latest report about url said it was down."""
    return f"{DOWN} {url} is down" in message


class UptimeCog(DakarCog, name="Uptime"):
    def __init__(self, bot: DakarBot):
        super().__init__(bot)
        if settings.UPTIME_URLS and settings.UPTIME_CHANNEL_ID:
            self.check_websites.start()

    def cog_unload(self) -> None:
        self.check_websites.cancel()

    @tasks.loop(minutes=1)
    async def check_websites(self) -> None:
        channel = self.bot.get_channel(settings.UPTIME_CHANNEL_ID)
        if not isinstance(channel, discord.TextChannel):
            logger.warning("Uptime channel %s not found", settings.UPTIME_CHANNEL_ID)
            return
        for url in settings.UPTIME_URLS:
            problem = await self._problem(url)
            if problem:
                await self._post(channel, f"{DOWN} {url} is down: {problem}")
            elif await self._last_report_was_down(channel, url):
                await self._post(channel, f"{UP} {url} is back up.")

    @check_websites.error
    async def check_websites_error(self, error: BaseException) -> None:
        restart_crashed_loop(self.check_websites, error)

    @check_websites.before_loop
    async def before_check_websites(self) -> None:
        await self.bot.wait_until_ready()

    async def _problem(self, url: str) -> str | None:
        try:
            async with self.http_session.get(url, timeout=TIMEOUT, allow_redirects=False) as response:
                return None if response.status == 200 else f"it answered {response.status}."
        except asyncio.TimeoutError:
            return f"no answer within {TIMEOUT.total:.0f} seconds."
        except (aiohttp.ClientError, OSError) as error:
            return f"{type(error).__name__}: {error}"

    async def _last_report_was_down(self, channel: discord.TextChannel, url: str) -> bool:
        async for message in channel.history(limit=50):
            if message.author == self.bot.user and f" {url} is " in message.content:
                return is_down_report(message.content, url)
        return False

    async def _post(self, channel: discord.TextChannel, message: str) -> None:
        if settings.UPTIME_ROLE_ID:
            message = f"<@&{settings.UPTIME_ROLE_ID}> {message}"
        await channel.send(message, allowed_mentions=discord.AllowedMentions(roles=True))


def setup(bot: DakarBot) -> None:
    bot.add_cog(UptimeCog(bot))
