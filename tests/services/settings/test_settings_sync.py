"""
`_Settings` is the source of truth for the settings. These tests name every place
that has to be updated when a setting is added.
"""

from pathlib import Path
from typing import get_args

import pytest
from dotenv import dotenv_values

from moira.services.settings import base
from moira.services.settings.pydantic import _Settings
from tests.services.settings.helper import StaticSettingsService

ENV_DIST = Path(__file__).parents[3] / ".env.dist"
GROUPS = {
    bool: ("BooleanSetting", base.BooleanSetting),
    int: ("IntegerSetting", base.IntegerSetting),
    str: ("StringSetting", base.StringSetting),
}
FIELDS = {name.upper(): field for name, field in _Settings.model_fields.items()}


@pytest.mark.parametrize("env", FIELDS)
def test_setting_is_in_the_group_of_its_type(env):
    annotation = FIELDS[env].annotation
    assert annotation in GROUPS, f"{env} has the unsupported type {annotation}"
    group, alias = GROUPS[annotation]
    assert env in get_args(alias.__value__), (
        f"{env} is missing in {group} (moira/services/settings/base.py)"
    )


def test_literals_name_only_existing_settings():
    listed = {env for _, alias in GROUPS.values() for env in get_args(alias.__value__)}
    assert listed - FIELDS.keys() == set(), (
        "no field in _Settings (moira/services/settings/pydantic.py) for these literals"
    )


@pytest.mark.parametrize("env", FIELDS)
def test_static_settings_service_has_a_value(env):
    try:
        StaticSettingsService().get(env)
    except KeyError:
        pytest.fail(f"{env} has no default in tests/services/settings/helper.py")


def test_env_dist_lists_every_setting():
    missing = FIELDS.keys() - dotenv_values(ENV_DIST).keys()
    assert missing == set(), f"missing in .env.dist: {sorted(missing)}"
