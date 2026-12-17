import pytest

from aureka.evalset.world import Caller, Clock, World  # noqa: F401


@pytest.fixture
def world(tmp_path) -> World:
    return World(tmp_path)
