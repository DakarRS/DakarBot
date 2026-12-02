"""The dashboard's HTTP API. It runs inside the bot process, so it sees each server's
live roles, channels and members, and shares the bot's settings caches."""
from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .. import settings
from . import auth, cases, economy, filters, guilds, owner, public

if TYPE_CHECKING:
    from ..bot import DakarBot


def create_app(bot: "DakarBot") -> FastAPI:
    app = FastAPI(title="DakarBot", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.bot = bot
    if settings.SITE_URL != settings.API_URL:
        app.add_middleware(
            CORSMiddleware, allow_origins=[settings.SITE_URL], allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type"],
        )
    for module in (public, auth, guilds, filters, economy, cases, owner):
        app.include_router(module.router, prefix="/api")
    return app


class ApiServer(uvicorn.Server):
    task: asyncio.Task | None = None

    # The bot owns shutdown signals and stops this server from close().
    def capture_signals(self):
        return contextlib.nullcontext()

    async def stop(self) -> None:
        self.should_exit = True
        if self.task is not None:
            await self.task


def start(bot: "DakarBot", port: int) -> ApiServer:
    server = ApiServer(uvicorn.Config(
        create_app(bot), host="0.0.0.0", port=port, log_level="warning", timeout_graceful_shutdown=5,
    ))
    server.task = asyncio.create_task(server.serve())
    return server
