"""Moderation commands and the /moderation case group. base.py declares them and
commands/ implements them. Not to be confused with dakarbot.moderation, the domain code.
"""

from dakarbot.bot import DakarBot

from .base import ModerationCog


def setup(bot: DakarBot) -> None:
    bot.add_cog(ModerationCog(bot))
