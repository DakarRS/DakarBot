import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import discord
import httpx
import pytest

from dakarbot.api import auth, create_app
from dakarbot.api.access import AREAS
from dakarbot.api.public import build_command_list
from dakarbot.blacklist import Blacklist, BlacklistKind
from dakarbot.bot import DakarBot
from dakarbot.guild_settings import GuildSettings
from dakarbot.moderation import models
from dakarbot.moderation.models import Moderation, ModerationAction

MANAGER, MEMBER, OWNER, MODERATOR, ADMIN = 111, 222, 333, 444, 555
GUILD_ID, CHANNEL_ID, ROLE_ID, ADMIN_ROLE_ID = 1000, 2000, 3000, 3001


COMMANDS = [
    SimpleNamespace(name=name, default_member_permissions=discord.Permissions(**{permission: True}))
    for name, permission in (
        ("settings", "manage_guild"), ("bad-word", "manage_guild"), ("auto-response", "manage_guild"),
        ("levels-admin", "manage_guild"), ("shop-admin", "manage_guild"), ("moderation", "moderate_members"),
    )
]


def _member(user_id: int, **permissions: bool) -> MagicMock:
    member = MagicMock(id=user_id)
    member.guild_permissions = discord.Permissions(**permissions)
    return member


def _guild() -> MagicMock:
    guild = MagicMock(id=GUILD_ID, icon=None)
    guild.name = "Test"
    me = MagicMock()
    channel = MagicMock(spec=discord.TextChannel, id=CHANNEL_ID, position=0, guild=guild)
    channel.name = "general"
    channel.permissions_for.return_value = discord.Permissions(view_channel=True, send_messages=True)
    top = MagicMock(position=10)
    role = MagicMock(spec=discord.Role, id=ROLE_ID, managed=False, guild=guild, permissions=discord.Permissions.none())
    role.is_default.return_value = False
    role.__ge__ = lambda self, other: False
    admin = MagicMock(spec=discord.Role, id=ADMIN_ROLE_ID, managed=False, guild=guild,
                      permissions=discord.Permissions(administrator=True))
    admin.is_default.return_value = False
    me.top_role = top
    guild.me = me
    guild.owner = None
    members = {
        MANAGER: _member(MANAGER, manage_guild=True), MEMBER: _member(MEMBER),
        MODERATOR: _member(MODERATOR, moderate_members=True),
        ADMIN: _member(ADMIN, manage_guild=True, moderate_members=True),
    }
    guild.get_member = members.get
    guild.fetch_member = AsyncMock(side_effect=discord.NotFound(MagicMock(status=404), "Unknown Member"))
    guild.get_channel = {CHANNEL_ID: channel}.get
    guild.get_role = {ROLE_ID: role, ADMIN_ROLE_ID: admin}.get
    guild.text_channels = [channel]
    return guild


async def _is_owner(user) -> bool:
    return user.id == OWNER


@pytest.fixture
def bot(db):
    guild = _guild()
    return SimpleNamespace(
        pending_application_commands=COMMANDS,
        db=db, guild_settings=GuildSettings(db), guilds=[guild], get_guild={GUILD_ID: guild}.get,
        get_user=lambda _: None, blacklist=Blacklist(db), owner_ids={OWNER}, is_owner=_is_owner, application_id=None, user=None, http_session=None,
    )


async def _client(bot, user_id=None) -> httpx.AsyncClient:
    client = httpx.AsyncClient(transport=httpx.ASGITransport(app=create_app(bot)), base_url="http://test")
    if user_id is not None:
        token = await auth.Sessions(bot.db).create(auth.User(user_id, "someone", None))
        client.cookies.set(auth.SESSION_COOKIE, token)
    return client


async def test_login_creates_a_session_and_logout_ends_it(bot, monkeypatch):
    async def fake_fetch(session, code):
        assert code == "the-code"
        return auth.User(MANAGER, "manager", None)

    monkeypatch.setattr(auth, "fetch_discord_user", fake_fetch)
    async with await _client(bot) as client:
        assert (await client.get("/api/me")).status_code == 401
        client.cookies.set(auth.STATE_COOKIE, "abc")
        bad = await client.get("/api/auth/callback", params={"code": "the-code", "state": "xyz"})
        assert bad.headers["location"].endswith("login=failed")

        ok = await client.get("/api/auth/callback", params={"code": "the-code", "state": "abc"})
        assert ok.headers["location"].endswith("/dashboard")
        me = (await client.get("/api/me")).json()
        assert me["user"]["id"] == str(MANAGER)
        assert [g["id"] for g in me["guilds"]] == [str(GUILD_ID)]

        await client.post("/api/auth/logout")
        assert (await client.get("/api/me")).status_code == 401


async def test_expired_sessions_are_rejected(bot):
    token = await auth.Sessions(bot.db).create(auth.User(MANAGER, "manager", None))
    await bot.db.execute("UPDATE dashboard_sessions SET expires_at = $1", int(time.time()) - 1)
    assert await auth.Sessions(bot.db).get(token) is None


async def test_members_without_permissions_cant_see_the_server(bot):
    async with await _client(bot, MEMBER) as client:
        assert (await client.get("/api/me")).json()["guilds"] == []
        assert (await client.get(f"/api/guilds/{GUILD_ID}/settings")).status_code == 404


async def test_a_bad_field_saves_nothing(bot):
    async with await _client(bot, MANAGER) as client:
        url = f"/api/guilds/{GUILD_ID}/settings"
        response = await client.patch(url, json={"caps_enabled": True, "link_cooldown": "10x"})
        assert response.status_code == 400
        assert (await client.get(url)).json()["caps_enabled"] is False

        saved = (await client.patch(url, json={
            "caps_enabled": True, "link_cooldown": "30s", "anti_spam": 5, "log_channel_id": str(CHANNEL_ID),
            "level_up_target": "off", "invite_overrides": {str(CHANNEL_ID): False},
        })).json()
        assert saved["caps_enabled"] is True
        assert saved["link_cooldown"] == "30 seconds"
        assert saved["anti_spam"] == 5
        assert saved["log_channel_id"] == str(CHANNEL_ID)
        assert saved["level_up_target"] == "off"
        assert saved["invite_overrides"] == {str(CHANNEL_ID): False}

        cleared = (await client.patch(url, json={"anti_spam": None, "link_cooldown": None})).json()
        assert cleared["anti_spam"] is None and cleared["link_cooldown"] is None


async def test_unknown_channels_are_rejected(bot):
    async with await _client(bot, MANAGER) as client:
        response = await client.patch(f"/api/guilds/{GUILD_ID}/settings", json={"log_channel_id": "999"})
        assert response.status_code == 400


async def test_bad_word_validation_and_round_trip(bot):
    async with await _client(bot, MANAGER) as client:
        url = f"/api/guilds/{GUILD_ID}/bad-words"
        base = {"trigger_type": "regex", "trigger": "/fo+/i", "is_global": True}
        assert (await client.post(url, json={**base, "trigger": "fo+"})).status_code == 400
        assert (await client.post(url, json={**base, "is_global": False})).status_code == 400
        assert (await client.post(url, json={**base, "punishment": "ban", "duration": "1x"})).status_code == 400

        created = (await client.post(url, json={**base, "punishment": "mute", "duration": "1h"})).json()
        assert (created["trigger"], created["duration"]) == ("/fo+/i", "1 hour")

        scoped = {**base, "is_global": False, "channel_ids": [str(CHANNEL_ID)]}
        updated = (await client.put(f"{url}/{created['id']}", json=scoped)).json()
        assert updated["channel_ids"] == [str(CHANNEL_ID)] and updated["punishment"] == "none"
        assert (await client.delete(f"{url}/{created['id']}")).status_code == 204
        assert (await client.get(url)).json() == []


async def test_case_edits_follow_the_command_rules(bot):
    now = int(time.time())
    active = await models.create(bot.db, Moderation(
        id=None, guild_id=GUILD_ID, user_id=MEMBER, action=ModerationAction.MUTE, created=now, expire_time=now + 60,
    ))
    other_guild = await models.create(bot.db, Moderation(
        id=None, guild_id=GUILD_ID + 1, user_id=MEMBER, action=ModerationAction.BAN, created=now,
    ))
    async with await _client(bot, MODERATOR) as client:
        url = f"/api/guilds/{GUILD_ID}/cases"
        listed = (await client.get(url, params={"user_id": str(MEMBER)})).json()
        assert listed["total"] == 1 and listed["cases"][0]["id"] == active.id

        assert (await client.patch(f"{url}/{other_guild.id}", json={"reason": "x"})).status_code == 404
        assert (await client.patch(f"{url}/{active.id}", json={"count": 2})).status_code == 400

        unchanged = (await client.patch(f"{url}/{active.id}", json={"reason": "spam"})).json()
        assert unchanged["reason"] == "spam" and unchanged["expire_time"] == now + 60
        permanent = (await client.patch(f"{url}/{active.id}", json={"duration": None})).json()
        assert permanent["expire_time"] is None

        assert (await client.delete(f"{url}/{active.id}")).status_code == 204
        assert (await client.get(url)).json()["total"] == 0


async def test_roles_with_admin_permissions_cant_be_rewards_or_sold(bot):
    async with await _client(bot, MANAGER) as client:
        base = f"/api/guilds/{GUILD_ID}"
        assert (await client.put(f"{base}/level-rewards/5", json={"role_id": str(ADMIN_ROLE_ID)})).status_code == 400
        rewards = (await client.put(f"{base}/level-rewards/5", json={"role_id": str(ROLE_ID)})).json()
        assert rewards == [{"level": 5, "role_id": str(ROLE_ID)}]

        item = {"name": "VIP", "price": 100, "role_id": str(ADMIN_ROLE_ID)}
        assert (await client.post(f"{base}/shop", json=item)).status_code == 400
        created = (await client.post(f"{base}/shop", json={**item, "role_id": None})).json()
        assert (await client.delete(f"{base}/shop/{created['id']}")).status_code == 204
        assert (await client.get(f"{base}/shop")).json() == []


def test_command_list_hides_owner_commands():
    from dakarbot.bot import DakarBot

    sections = build_command_list(DakarBot().pending_application_commands)
    commands = {c["name"]: c for s in sections for c in s["commands"]}
    assert "/owner" not in commands and "/gifs" not in commands
    assert commands["/ban"]["permissions"] == ["Ban Members"]
    assert "/settings overview" in [s["name"] for s in commands["/settings"]["subcommands"]]
    assert commands["/about"]["user_app"] is True
    assert [o["name"] for o in commands["/pay"]["options"]] == ["member", "amount"]


async def test_blacklisted_users_are_locked_out(bot):
    async with await _client(bot, MANAGER) as client:
        await bot.blacklist.add(BlacklistKind.USER, MANAGER, None)
        assert (await client.get("/api/me")).status_code == 403
        assert (await client.get(f"/api/guilds/{GUILD_ID}/settings")).status_code == 403


@pytest.mark.parametrize("method,path", [
    ("GET", "/servers"), ("POST", f"/servers/{GUILD_ID}/leave"), ("GET", "/blacklist"), ("POST", "/blacklist"),
    ("DELETE", "/blacklist/user/5"), ("GET", "/users/5"),
])
async def test_owner_tools_are_hidden_from_managers(bot, method, path):
    bot.guilds[0].leave = AsyncMock()
    async with await _client(bot, MANAGER) as client:
        body = {"kind": "user", "id": "5"} if path == "/blacklist" and method == "POST" else None
        assert (await client.request(method, f"/api/owner{path}", json=body)).status_code == 404
        assert (await client.get("/api/me")).json()["owner"] is False
    bot.guilds[0].leave.assert_not_awaited()
    assert await bot.blacklist.list() == []


async def test_owner_blacklist_rules(bot):
    guild = bot.guilds[0]
    guild.leave = AsyncMock()
    async with await _client(bot, OWNER) as client:
        url = "/api/owner/blacklist"
        assert (await client.post(url, json={"kind": "user", "id": str(OWNER)})).status_code == 400
        assert (await client.post(url, json={"kind": "user", "id": str(2**63)})).status_code == 422

        user = {"kind": "user", "id": str(MEMBER), "reason": "spam"}
        bot.get_or_fetch_user = AsyncMock(side_effect=discord.HTTPException(MagicMock(status=500), "down"))
        assert (await client.post(url, json=user)).status_code == 201
        assert (await client.post(url, json=user)).status_code == 400
        assert bot.blacklist.is_blacklisted(BlacklistKind.USER, MEMBER)
        guild.leave.assert_not_awaited()

        server = await client.post(url, json={"kind": "server", "id": str(GUILD_ID)})
        assert server.json() == {"left_server": "Test"}
        guild.leave.assert_awaited_once()

        bot.get_guild = {}.get
        names = {e["id"]: e["name"] for e in (await client.get(url)).json()}
        assert names == {str(MEMBER): None, str(GUILD_ID): "Test"}
        assert (await client.delete(f"{url}/user/{MEMBER}")).status_code == 204
        assert not bot.blacklist.is_blacklisted(BlacklistKind.USER, MEMBER)
        assert (await client.delete(f"{url}/user/{MEMBER}")).status_code == 404


async def test_owner_can_leave_a_server(bot):
    guild = bot.guilds[0]
    guild.leave = AsyncMock()
    async with await _client(bot, OWNER) as client:
        assert (await client.post("/api/owner/servers/9/leave")).status_code == 404
        assert (await client.post(f"/api/owner/servers/{GUILD_ID}/leave")).status_code == 204
    guild.leave.assert_awaited_once()


async def test_owner_support_access_is_marked_and_logged(bot, caplog):
    caplog.set_level("INFO", logger="dakarbot.api")
    base = f"/api/guilds/{GUILD_ID}"
    async with await _client(bot, OWNER) as client:
        assert (await client.get(f"{base}/settings")).status_code == 200
        assert "Support access" not in caplog.text
        assert (await client.patch(f"{base}/settings", json={"caps_enabled": True})).json()["caps_enabled"] is True
        assert f"Support access: owner {OWNER}, PATCH" in caplog.text
        # No role of their own to compare, but the other role checks still apply.
        assert (await client.put(f"{base}/level-rewards/5", json={"role_id": str(ROLE_ID)})).status_code == 200
        assert (await client.put(f"{base}/level-rewards/5", json={"role_id": str(ADMIN_ROLE_ID)})).status_code == 400
        assert (await client.get("/api/guilds/9/settings")).status_code == 404
        bot.guilds[0].roles = []
        assert (await client.get(base)).json()["support"] is True
    async with await _client(bot, MANAGER) as client:
        assert (await client.get(base)).json()["support"] is False
    async with await _client(bot, 999) as client:
        assert (await client.get(base)).status_code == 404


async def test_dashboard_parts_are_read_only_without_their_commands_permission(bot):
    base = f"/api/guilds/{GUILD_ID}"
    bot.guilds[0].roles = []
    parts = ("settings", "punishments", "bad-words", "auto-responses", "level-rewards", "shop", "cases")
    changes = {
        "settings": ("PATCH", "settings", {"caps_enabled": True}),
        "ladder": ("PUT", "punishments/2", {"action": "kick"}),
        "muted role": ("PUT", "muted-role", {}),
        "bad word": ("DELETE", "bad-words/1", None),
        "auto-response": ("DELETE", "auto-responses/1", None),
        "level reward": ("DELETE", "level-rewards/1", None),
        "shop": ("DELETE", "shop/1", None),
        "case": ("DELETE", "cases/1", None),
    }

    async def access(user_id):
        async with await _client(bot, user_id) as client:
            viewed = {(await client.get(f"{base}/{part}")).status_code for part in parts}
            denied = [name for name, (method, path, body) in changes.items()
                      if (await client.request(method, f"{base}/{path}", json=body)).status_code == 403]
            return viewed, denied, (await client.get(base)).json()

    viewed, denied, overview = await access(MODERATOR)
    assert viewed == {200}
    assert denied == [name for name in changes if name != "case"]
    assert overview["areas"] == ["moderation"]
    assert len(overview["channels"]) == 1
    assert await bot.guild_settings.get_caps_enabled(GUILD_ID) is False

    viewed, denied, _ = await access(MANAGER)
    assert viewed == {200}
    assert denied == ["case"]

    viewed, denied, overview = await access(ADMIN)
    assert denied == []
    assert overview["support"] is False

    async with await _client(bot, MEMBER) as client:
        assert (await client.get(f"{base}/cases")).status_code == 404
        assert (await client.delete(f"{base}/cases/1")).status_code == 404


async def test_private_channels_are_hidden_from_people_who_only_view_settings(bot):
    bot.guilds[0].roles = []
    bot.guilds[0].text_channels[0].permissions_for.return_value = discord.Permissions.none()
    async with await _client(bot, MODERATOR) as client:
        assert (await client.get(f"/api/guilds/{GUILD_ID}")).json()["channels"] == []
    async with await _client(bot, MANAGER) as client:
        assert len((await client.get(f"/api/guilds/{GUILD_ID}")).json()["channels"]) == 1


async def test_a_command_everyone_can_use_opens_nothing(bot):
    bot.pending_application_commands = [SimpleNamespace(name="settings", default_member_permissions=None)]
    async with await _client(bot, ADMIN) as client:
        assert (await client.get(f"/api/guilds/{GUILD_ID}/settings")).status_code == 404
        assert (await client.get(f"/api/guilds/{GUILD_ID}/shop")).status_code == 404


def test_every_dashboard_area_is_a_restricted_command():
    commands = {c.name: c.default_member_permissions for c in DakarBot().pending_application_commands}
    assert all(commands[area] is not None and commands[area].value for area in AREAS)
