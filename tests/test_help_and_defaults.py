from unittest.mock import AsyncMock, MagicMock

import discord

from dakarbot.guild_settings import DISABLED, GuildSettings
from dakarbot.help import HelpCommand, Viewer, build_sections, shows_setup_tips, usable
from dakarbot.moderation.models import ModeratedMember

GUILD = discord.InteractionContextType.guild
BOT_DM = discord.InteractionContextType.bot_dm
GUILD_INSTALL = discord.IntegrationType.guild_install
USER_INSTALL = discord.IntegrationType.user_install


def _command(label="/x", section="Utility", contexts=(GUILD,), types=(GUILD_INSTALL,),
             permissions=None, guild_ids=None, owner_only=False) -> HelpCommand:
    return HelpCommand(label, section, frozenset(contexts), frozenset(types), permissions,
                       frozenset(guild_ids) if guild_ids else None, owner_only)


def _viewer(context=GUILD, guild_id=1, guild_installed=True, user_installed=False,
            permissions=discord.Permissions.none(), is_owner=False) -> Viewer:
    return Viewer(context, guild_id, guild_installed, user_installed, permissions, is_owner)


def test_member_doesnt_see_commands_needing_permissions_they_lack():
    ban = _command("/ban", permissions=discord.Permissions(ban_members=True).value)
    assert not usable(ban, _viewer())
    assert usable(ban, _viewer(permissions=discord.Permissions(ban_members=True)))
    assert usable(ban, _viewer(permissions=discord.Permissions(administrator=True)))


def test_guild_only_commands_hidden_in_dms():
    settings_cmd = _command("/settings")
    assert not usable(settings_cmd, _viewer(context=BOT_DM, guild_id=None, permissions=None))
    everywhere = _command("/avatar", contexts=(GUILD, BOT_DM), types=(GUILD_INSTALL, USER_INSTALL))
    assert usable(everywhere, _viewer(context=BOT_DM, guild_id=None, permissions=None))


def test_user_install_in_foreign_server_only_shows_user_installable_commands():
    viewer = _viewer(guild_installed=False, user_installed=True)
    assert not usable(_command("/balance"), viewer)
    assert usable(_command("/avatar", types=(GUILD_INSTALL, USER_INSTALL)), viewer)


def test_owner_and_home_guild_commands_hidden_from_others():
    owner_cmd = _command("/owner", owner_only=True)
    assert not usable(owner_cmd, _viewer(permissions=discord.Permissions(administrator=True)))
    assert usable(owner_cmd, _viewer(is_owner=True))
    home_only = _command("/gifs", guild_ids={99})
    assert not usable(home_only, _viewer(guild_id=1))
    assert usable(home_only, _viewer(guild_id=99))


def test_sections_are_ordered_and_sorted():
    commands = [_command("/work", "Economy"), _command("/balance", "Economy"), _command("/slots", "Games"),
                _command("/ban", "Moderation", permissions=discord.Permissions(ban_members=True).value)]
    assert build_sections(commands, _viewer()) == [("Economy", ["/balance", "/work"]), ("Games", ["/slots"])]


def test_setup_tips_only_for_server_managers():
    assert not shows_setup_tips(_viewer())
    assert shows_setup_tips(_viewer(permissions=discord.Permissions(manage_guild=True)))
    assert not shows_setup_tips(_viewer(guild_installed=False, permissions=discord.Permissions(manage_guild=True)))


async def test_automod_is_off_in_a_fresh_server(db):
    gs = GuildSettings(db)
    assert await gs.get_link_cooldown(1) == DISABLED
    assert await gs.get_attachment_cooldown(1) == DISABLED
    assert await gs.get_anti_spam(1) == DISABLED
    assert await gs.get_similar_messages(1) == DISABLED
    assert await gs.get_caps_enabled(1) is False


async def test_long_mute_without_muted_role_doesnt_dm_the_member():
    guild_settings = MagicMock(get_muted_role_id=AsyncMock(return_value=None))
    member = MagicMock(spec=discord.Member, send=AsyncMock(), add_roles=AsyncMock())
    moderated = ModeratedMember(MagicMock(), guild_settings, MagicMock(), member)
    assert await moderated.mute("spam", None, 1, duration=None) is None
    member.send.assert_not_awaited()
    member.add_roles.assert_not_awaited()
