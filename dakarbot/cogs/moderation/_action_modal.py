"""Shared base for the moderation modals: the reason/comment fields and building a
context from the modal submit. Each concrete modal lives in its command's own file.
"""
from typing import TYPE_CHECKING, Optional, Union

import discord

from dakarbot.ui import report_interaction_error

if TYPE_CHECKING:
    from .base import ModerationCog


class ActionModal(discord.ui.Modal):
    def __init__(
        self, cog: "ModerationCog", target: Union[discord.Member, discord.User], action_label: str
    ):
        super().__init__(title=f"{action_label.title()} {target.display_name}"[:45])
        self.cog = cog
        self.target = target
        self.reason_input = discord.ui.InputText(label="Reason", required=False, max_length=500)
        self.comment_input = discord.ui.InputText(
            label="Comment (internal, not shown to user)", required=False, max_length=500
        )
        self.add_item(self.reason_input)
        self.add_item(self.comment_input)

    @property
    def reason(self) -> str:
        return self.reason_input.value or "No reason provided."

    @property
    def comment(self) -> Optional[str]:
        return self.comment_input.value or None

    async def on_error(self, error: Exception, interaction: discord.Interaction) -> None:
        await report_interaction_error(f"{type(self).__name__} for {self.target}", error, interaction)

    def application_context(self, interaction: discord.Interaction) -> discord.ApplicationContext:
        return self.cog.bot.get_application_context(interaction)
