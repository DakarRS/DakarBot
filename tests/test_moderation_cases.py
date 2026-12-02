import pytest

from dakarbot.moderation import models
from dakarbot.moderation.models import CaseEditError, Moderation, ModerationAction


def _case(action=ModerationAction.MUTE, moderator=10, created=1000, active=True, **kwargs) -> Moderation:
    return Moderation(id=None, guild_id=1, user_id=2, action=action, created=created,
                      moderator=moderator, active=active, **kwargs)


async def test_recent_by_others_only_counts_other_moderators_and_trigger_actions(db):
    await models.create(db, _case(ModerationAction.BAN, moderator=11, created=1000))
    await models.create(db, _case(ModerationAction.STRIKE, moderator=10, created=1000))  # same moderator
    await models.create(db, _case(ModerationAction.UNBAN, moderator=11, created=1000))  # not a trigger
    await models.create(db, _case(ModerationAction.KICK, moderator=11, created=10))  # too old
    recent = await models.get_recent_by_others(db, 1, 2, exclude_moderator=10, since=500)
    assert [m.action for m in recent] == [ModerationAction.BAN]


def test_edit_needs_a_field():
    with pytest.raises(CaseEditError):
        models.apply_edit(_case())


def test_edit_duration_from_creation_and_permanent():
    case = _case(created=1000)
    models.apply_edit(case, duration=60)
    assert case.expire_time == 1060
    models.apply_edit(case, duration=None)
    assert case.expire_time is None


def test_edit_rejects_duration_on_inactive_case_without_changing_it():
    case = _case(active=False, reason="old")
    with pytest.raises(CaseEditError):
        models.apply_edit(case, reason="new", duration=60)
    assert case.reason == "old"


def test_edit_count_only_for_strikes_and_pardons():
    with pytest.raises(CaseEditError):
        models.apply_edit(_case(ModerationAction.BAN), count=2)
    pardon = _case(ModerationAction.PARDON)
    models.apply_edit(pardon, count=3)
    assert pardon.value == -3
