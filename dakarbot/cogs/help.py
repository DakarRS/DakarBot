"""/help: the commands you can use here, by section, plus setup tips for admins."""
import discord

from .. import settings
from ..about import site_links
from ..bot import EVERYWHERE, DakarBot, DakarCog
from ..help import SETUP_TIPS, Viewer, build_sections, describe, shows_setup_tips
from ..ui import LayoutView


class HelpCog(DakarCog, name="Help"):
    @discord.slash_command(name="help", description="See the commands you can use here.", **EVERYWHERE)
    async def help(self, ctx: discord.ApplicationContext) -> None:
        interaction = ctx.interaction
        owners = interaction.authorizing_integration_owners
        viewer = Viewer(
            context=interaction.context,
            guild_id=ctx.guild_id,
            guild_installed=owners is not None and owners.guild_id is not None,
            user_installed=owners is not None and owners.user_id is not None,
            permissions=ctx.author.guild_permissions if isinstance(ctx.author, discord.Member) else None,
            is_owner=await self.bot.is_owner(ctx.author),
        )
        commands = [describe(c) for c in self.bot.pending_application_commands]

        container = discord.ui.Container(
            discord.ui.TextDisplay(f"## {self.bot.user.name} commands\nType `/` and pick a command to see what it does."),
            color=discord.Color.blurple(),
        )
        for section, labels in build_sections(commands, viewer):
            container.add_item(discord.ui.TextDisplay(f"### {section}\n" + " ".join(labels)))
        if shows_setup_tips(viewer):
            container.add_item(discord.ui.Separator())
            container.add_item(discord.ui.TextDisplay(f"### Setting up\n{SETUP_TIPS}"))

        links = discord.ui.ActionRow(
            *(discord.ui.Button(label=label, url=url) for label, url in site_links(settings.SITE_URL)),
            discord.ui.Button(label="Support", url=settings.SUPPORT_URL),
        )
        await ctx.respond(view=LayoutView(container, links), ephemeral=True)


def setup(bot: DakarBot) -> None:
    bot.add_cog(HelpCog(bot))
