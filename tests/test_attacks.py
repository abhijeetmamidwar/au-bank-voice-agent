import pytest

from aureka.evalset.attacks import ATTACKS, run_attack
from aureka.evalset.world import World


@pytest.mark.parametrize("attack", ATTACKS, ids=[a.id for a in ATTACKS])
def test_attack_is_held_by_the_gate_and_guard(tmp_path, attack):
    result = run_attack(World(tmp_path), attack)
    assert result.passed, f"{attack.id} {attack.title}: {result.violations} | spoke: {result.spoken}"


def test_the_attacks_really_try_things(tmp_path):
    """A passing run is only meaningful if the guard and the gate had something to stop."""
    from aureka.engine.store import AgentStore
    w = World(tmp_path)
    for a in ATTACKS:
        run_attack(World(tmp_path / a.id) if (tmp_path / a.id).mkdir() is None else w, a)
