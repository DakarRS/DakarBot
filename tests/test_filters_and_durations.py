from unittest.mock import MagicMock

import pytest

from dakarbot.data_transfer.modbot import _import_guild_config
from dakarbot.filtering.models import AutoResponse, edit_trigger, set_scope
from dakarbot.filtering.triggers import FilterError, TriggerType, parse_regex_literal, parse_trigger
from dakarbot.guild_settings import GuildSettings
from dakarbot.moderation.duration import parse_duration_option


def _response(**kwargs) -> AutoResponse:
    defaults = dict(id=1, guild_id=1, trigger=parse_trigger("include", "hi"), response="hey",
                    is_global=True, channel_ids=[])
    return AutoResponse(**{**defaults, **kwargs})


def test_regex_trigger_keeps_pattern_and_flags():
    trigger = parse_trigger("regex", "/fo+/i")
    assert (trigger.type, trigger.content, trigger.flags) == (TriggerType.REGEX, "fo+", "i")
    assert parse_regex_literal(r"/a\/b/")[2].search("a/b")


@pytest.mark.parametrize("kind,value", [("regex", "fo+"), ("regex", "/(/"), ("include", ""), ("nope", "x")])
def test_bad_triggers_are_rejected(kind, value):
    with pytest.raises(FilterError):
        parse_trigger(kind, value)


def test_editing_only_the_type_of_a_regex_trigger_keeps_its_pattern():
    item = _response(trigger=parse_trigger("regex", "/fo+/i"))
    edit_trigger(item, "regex", None)
    assert (item.trigger.content, item.trigger.flags) == ("fo+", "i")


def test_scope_must_be_global_or_have_channels():
    item = _response()
    with pytest.raises(FilterError):
        set_scope(item, False, None)
    set_scope(item, False, [5])
    assert (item.is_global, item.channel_ids) == (False, [5])


def test_strict_duration_option():
    assert parse_duration_option(None) is None
    assert parse_duration_option("1h") == 3600
    with pytest.raises(ValueError):
        parse_duration_option("10x")


async def test_import_skips_strike_ladder_steps(db):
    gs = GuildSettings(db)
    guild = MagicMock(id=1, get_channel=lambda _: None, get_role=lambda _: None)
    config = {"punishments": {"2": {"action": "strike", "count": 1}, "3": {"action": "ban"}}}
    await _import_guild_config(gs, guild, config)
    ladder = await gs.get_punishment_ladder(1)
    assert 3 in ladder and 2 not in ladder
