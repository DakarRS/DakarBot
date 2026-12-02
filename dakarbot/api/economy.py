"""Level role rewards and the shop. Roles get the same checks as the commands."""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Response
from pydantic import BaseModel, Field

from ..economy.balances import MAX_BALANCE
from ..economy.shop import MAX_DESCRIPTION_LENGTH, MAX_NAME_LENGTH, Shop, ShopError, ShopItem
from ..leveling.levels import LevelError, Levels
from ..permissions import role_problem
from .access import Managed, ManagedGuild
from .deps import Bot, Snowflake, bad_request, not_found

router = APIRouter(prefix="/guilds/{guild_id}")


def _giveable_role(managed: Managed, role_id: int) -> int:
    role = managed.role(role_id)
    if problem := role_problem(role, managed.member):
        raise bad_request(problem)
    return role.id


class RewardIn(BaseModel):
    role_id: Snowflake


@router.get("/level-rewards")
async def list_rewards(managed: ManagedGuild, bot: Bot) -> list[dict[str, Any]]:
    rewards = await Levels(bot.db).rewards(managed.guild.id)
    return [{"level": level, "role_id": str(role_id)} for level, role_id in rewards]


@router.put("/level-rewards/{level}")
async def put_reward(level: int, body: RewardIn, managed: ManagedGuild, bot: Bot) -> list[dict[str, Any]]:
    try:
        await Levels(bot.db).set_reward(managed.guild.id, level, _giveable_role(managed, body.role_id))
    except LevelError as exc:
        raise bad_request(str(exc)) from None
    return await list_rewards(managed, bot)


@router.delete("/level-rewards/{level}")
async def delete_reward(level: int, managed: ManagedGuild, bot: Bot) -> list[dict[str, Any]]:
    if not await Levels(bot.db).remove_reward(managed.guild.id, level):
        raise not_found("That level has no reward.")
    return await list_rewards(managed, bot)


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=MAX_NAME_LENGTH)
    price: int = Field(ge=1, le=MAX_BALANCE)
    role_id: Optional[Snowflake] = None
    description: Optional[str] = Field(None, max_length=MAX_DESCRIPTION_LENGTH)


def _item_out(item: ShopItem) -> dict[str, Any]:
    return {
        "id": item.id, "name": item.name, "price": item.price,
        "role_id": str(item.role_id) if item.role_id else None, "description": item.description,
    }


@router.get("/shop")
async def list_items(managed: ManagedGuild, bot: Bot) -> list[dict[str, Any]]:
    return [_item_out(i) for i in await Shop(bot.db).list(managed.guild.id)]


@router.post("/shop", status_code=201)
async def add_item(body: ItemIn, managed: ManagedGuild, bot: Bot) -> dict[str, Any]:
    role_id = _giveable_role(managed, body.role_id) if body.role_id else None
    try:
        item = await Shop(bot.db).add(
            managed.guild.id, body.name, body.price, role_id=role_id, description=body.description or None
        )
    except ShopError as exc:
        raise bad_request(str(exc)) from None
    return _item_out(item)


@router.delete("/shop/{item_id}", status_code=204)
async def remove_item(item_id: int, managed: ManagedGuild, bot: Bot) -> Response:
    shop = Shop(bot.db)
    item = next((i for i in await shop.list(managed.guild.id) if i.id == item_id), None)
    if item is None:
        raise not_found("That item isn't in the shop.")
    await shop.remove(managed.guild.id, item.name)
    return Response(status_code=204)
