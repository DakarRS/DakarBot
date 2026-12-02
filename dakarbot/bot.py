"""DakarBot client: intents, presence, and cog loading."""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Optional

import aiohttp
import discord
from discord.ext import commands

from . import api, settings
from .blacklist import Blacklist
from .channel_settings import ChannelSettings
from .db import Database
from .error_reporting import DiscordLogHandler, ErrorReporter
from .games.wagers import Wagers
from .guild_settings import GuildSettings
from .social.gifs import GifStore
from .social.seed_gifs import SEED_GIFS

logger = logging.getLogger("dakarbot")

COGS_PACKAGE = "dakarbot.cogs"
COGS_DIR = Path(__file__).parent / "cogs"


def build_intents() -> discord.Intents:
    intents = discord.Intents.default()
    intents.guilds = True
    intents.members = True
    intents.bans = True
    intents.message_content = True
    intents.guild_messages = True
    intents.guild_reactions = True
    intents.dm_messages = True
    return intents


class DakarBot(commands.AutoShardedBot):
    def __init__(self):
        super().__init__(
            intents=build_intents(),
            allowed_mentions=discord.AllowedMentions(everyone=False, users=True, roles=True),
            status=discord.Status.dnd,
            activity=discord.CustomActivity(name="Watching you"),
            owner_ids=set(settings.OWNER_IDS),
            debug_guilds=settings.DEBUG_GUILD_IDS,
            # Pycord also offers commands in the bot's DMs by default; most need a server.
            # Commands that work anywhere opt in with EVERYWHERE.
            default_command_contexts={discord.InteractionContextType.guild},
        )
        self.db: Optional[Database] = None
        self.guild_settings: Optional[GuildSettings] = None
        self.channel_settings: Optional[ChannelSettings] = None
        self.blacklist: Optional[Blacklist] = None
        self.http_session: Optional[aiohttp.ClientSession] = None
        self.api_server: Optional[api.ApiServer] = None
        self.started_at = time.time()
        # Messages the bot deleted itself, so the logging cog doesn't report them as a
        # user's message vanishing. Removed when the delete event arrives.
        self.recently_deleted_message_ids: set[int] = set()
        self._load_cogs()

    def _load_cogs(self) -> None:
        # Not load_extensions(recursive=True): it resolves the folder from the cwd and
        # silently loads nothing when started elsewhere. A cog is a cogs/<name>.py file
        # or a cogs/<name>/ package; names starting with _ are helpers, not cogs.
        names = set()
        for path in COGS_DIR.iterdir():
            if path.name.startswith("_"):
                continue
            if path.is_file() and path.suffix == ".py":
                names.add(path.stem)
            elif path.is_dir() and (path / "__init__.py").is_file():
                names.add(path.name)

        for name in sorted(names):
            extension = f"{COGS_PACKAGE}.{name}"
            try:
                self.load_extension(extension)
                logger.info("Loaded cog %s", extension)
            except Exception:
                logger.exception("Failed to load cog %s", extension)

    async def start(self, token: str, *, reconnect: bool = True) -> None:
        # pycord has no setup_hook, so async setup runs here, before login.
        if settings.ERROR_CHANNEL_ID:
            reporter = ErrorReporter(self, settings.ERROR_CHANNEL_ID)
            reporter.start()
            logging.getLogger().addHandler(DiscordLogHandler(reporter))
        self.db = await Database.connect()
        self.guild_settings = GuildSettings(self.db)
        self.channel_settings = ChannelSettings(self.db)
        self.blacklist = Blacklist(self.db)
        await self.blacklist.load()
        gifs = GifStore(self.db)
        await gifs.seed_if_empty(SEED_GIFS)
        await gifs.repair_legacy_urls()
        refunded = await Wagers(self.db).refund_all()
        if refunded:
            logger.info("Refunded %d bets from games cut short by the restart", refunded)
        self.http_session = aiohttp.ClientSession(headers={"User-Agent": "DakarBot (Discord bot)"})
        if settings.DASHBOARD_PORT:
            self.api_server = api.start(self, settings.DASHBOARD_PORT)
        await super().start(token, reconnect=reconnect)

    async def delete_message(self, message: discord.Message, reason: Optional[str] = None) -> None:
        """Delete a message without the logging cog reporting it as a user's delete.
        With a reason, on_automod_delete fires so the log shows why it was removed."""
        self.recently_deleted_message_ids.add(message.id)
        await message.delete()
        if reason:
            self.dispatch("automod_delete", message, reason)

    async def close(self) -> None:
        if self.api_server is not None:
            await self.api_server.stop()
        if self.http_session is not None:
            await self.http_session.close()
        if self.db is not None:
            await self.db.close()
        await super().close()

    async def on_error(self, event_method: str, *args, **kwargs) -> None:
        # pycord's default only prints; logging it gets it reported.
        logger.exception("Unhandled error in event %s", event_method)

    async def on_ready(self) -> None:
        logger.info("Logged in as %s (%s)", self.user, self.user.id if self.user else "unknown")


# For commands that only reply, so they also work as a user-installed app: in DMs,
# group chats and servers the bot isn't in.
EVERYWHERE = {
    "integration_types": {discord.IntegrationType.guild_install, discord.IntegrationType.user_install},
    "contexts": {
        discord.InteractionContextType.guild,
        discord.InteractionContextType.bot_dm,
        discord.InteractionContextType.private_channel,
    },
}


class DakarCog(commands.Cog):
    """Shared base for DakarBot's cogs: bot/db/guild_settings access."""

    def __init__(self, bot: DakarBot):
        self.bot = bot

    @property
    def db(self) -> Database:
        assert self.bot.db is not None
        return self.bot.db

    @property
    def guild_settings(self) -> GuildSettings:
        assert self.bot.guild_settings is not None
        return self.bot.guild_settings

    @property
    def channel_settings(self) -> ChannelSettings:
        assert self.bot.channel_settings is not None
        return self.bot.channel_settings

    @property
    def blacklist(self) -> Blacklist:
        assert self.bot.blacklist is not None
        return self.bot.blacklist

    @property
    def http_session(self) -> aiohttp.ClientSession:
        assert self.bot.http_session is not None
        return self.bot.http_session
