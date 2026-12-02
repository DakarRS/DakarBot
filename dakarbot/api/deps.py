"""Shared request dependencies and types."""
from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, Any

from fastapi import Depends, HTTPException, Request
from pydantic import BeforeValidator, PlainSerializer

if TYPE_CHECKING:
    from ..bot import DakarBot


def get_bot(request: Request) -> "DakarBot":
    return request.app.state.bot


Bot = Annotated[Any, Depends(get_bot)]

# Snowflakes go out as strings: they're too big for a JavaScript number.
Snowflake = Annotated[int, BeforeValidator(lambda v: int(v) if isinstance(v, str) and v.isdigit() else v),
                      PlainSerializer(str, return_type=str)]


def bad_request(message: str) -> HTTPException:
    return HTTPException(400, message)


def not_found(message: str = "Not found.") -> HTTPException:
    return HTTPException(404, message)
