"""Discord login and cookie sessions. Only the `identify` scope is needed: the bot
already knows which servers a user can manage."""
from __future__ import annotations

import hashlib
import secrets
import time
from dataclasses import dataclass
from typing import Annotated, Optional
from urllib.parse import urlencode

import aiohttp
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse

from .. import settings
from ..blacklist import BlacklistKind
from ..db import Database
from .deps import Bot

SESSION_COOKIE = "dakarbot_session"
STATE_COOKIE = "dakarbot_oauth_state"
SESSION_SECONDS = 30 * 24 * 3600
DISCORD_API = "https://discord.com/api/v10"

router = APIRouter(prefix="/auth")


@dataclass(frozen=True)
class User:
    id: int
    username: str
    avatar: Optional[str]

    @property
    def avatar_url(self) -> Optional[str]:
        return f"https://cdn.discordapp.com/avatars/{self.id}/{self.avatar}.png" if self.avatar else None


class LoginError(Exception):
    pass


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Sessions:
    def __init__(self, db: Database):
        self._db = db

    async def create(self, user: User) -> str:
        token = secrets.token_urlsafe(32)
        now = int(time.time())
        await self._db.execute("DELETE FROM dashboard_sessions WHERE expires_at < $1", now)
        await self._db.execute(
            "INSERT INTO dashboard_sessions (token_hash, user_id, username, avatar, expires_at)"
            " VALUES ($1, $2, $3, $4, $5)",
            _hash(token), user.id, user.username, user.avatar, now + SESSION_SECONDS,
        )
        return token

    async def get(self, token: str) -> Optional[User]:
        row = await self._db.fetchone(
            "SELECT user_id, username, avatar FROM dashboard_sessions WHERE token_hash = $1 AND expires_at > $2",
            _hash(token), int(time.time()),
        )
        return User(row["user_id"], row["username"], row["avatar"]) if row else None

    async def delete(self, token: str) -> None:
        await self._db.execute("DELETE FROM dashboard_sessions WHERE token_hash = $1", _hash(token))


async def fetch_discord_user(session: aiohttp.ClientSession, code: str) -> User:
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": f"{settings.API_URL}/api/auth/callback",
    }
    auth = aiohttp.BasicAuth(settings.CLIENT_ID, settings.CLIENT_SECRET)
    async with session.post(f"{DISCORD_API}/oauth2/token", data=data, auth=auth) as resp:
        if resp.status != 200:
            raise LoginError(f"token exchange failed with {resp.status}")
        access_token = (await resp.json())["access_token"]
    async with session.get(f"{DISCORD_API}/users/@me", headers={"Authorization": f"Bearer {access_token}"}) as resp:
        if resp.status != 200:
            raise LoginError(f"user lookup failed with {resp.status}")
        user = await resp.json()
    return User(int(user["id"]), user.get("global_name") or user["username"], user.get("avatar"))


def _set_cookie(response: Response, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        name, value, max_age=max_age, httponly=True, samesite="lax", secure=settings.API_URL.startswith("https://")
    )


@router.get("/login")
async def login() -> RedirectResponse:
    if not settings.CLIENT_ID or not settings.CLIENT_SECRET:
        raise HTTPException(503, "Login isn't set up.")
    state = secrets.token_urlsafe(16)
    query = urlencode({
        "client_id": settings.CLIENT_ID,
        "redirect_uri": f"{settings.API_URL}/api/auth/callback",
        "response_type": "code",
        "scope": "identify",
        "state": state,
        "prompt": "none",
    })
    response = RedirectResponse(f"https://discord.com/oauth2/authorize?{query}", status_code=302)
    _set_cookie(response, STATE_COOKIE, state, 600)
    return response


@router.get("/callback")
async def callback(request: Request, bot: Bot, code: str = "", state: str = "") -> RedirectResponse:
    failed = RedirectResponse(f"{settings.SITE_URL}/?login=failed", status_code=303)
    expected = request.cookies.get(STATE_COOKIE)
    if not code or not expected or not secrets.compare_digest(state, expected):
        return failed
    try:
        user = await fetch_discord_user(bot.http_session, code)
    except (LoginError, aiohttp.ClientError):
        return failed
    token = await Sessions(bot.db).create(user)
    response = RedirectResponse(f"{settings.SITE_URL}/dashboard", status_code=303)
    _set_cookie(response, SESSION_COOKIE, token, SESSION_SECONDS)
    response.delete_cookie(STATE_COOKIE)
    return response


@router.post("/logout", status_code=204)
async def logout(request: Request, response: Response, bot: Bot) -> None:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        await Sessions(bot.db).delete(token)
    response.delete_cookie(SESSION_COOKIE)


async def current_user(request: Request, bot: Bot) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user = await Sessions(bot.db).get(token) if token else None
    if user is None:
        raise HTTPException(401, "You have to sign in first.")
    if bot.blacklist.is_blacklisted(BlacklistKind.USER, user.id):
        raise HTTPException(403, "You can't use this bot.")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
