"""game/match/units.py — фабрики боевых единиц ИИ: копия танка игрока и симметричные пары."""
import random

from ai import ARCHETYPES, Bot, DEFAULT_SKILL, fit_loadout, make_brain, mirror_archetype
from engine import ENEMY_TEAM, PLAYER_TEAM
from vehicles import VEHICLE_TYPES, make_vehicle
from ..content import texts

def make_mirror_unit(session, team, paint, rng, title=None):
    """Бот, чья техника точная копия техники игрока (в том числе дизайн деталей)."""
    spec = session.spec()
    tank = make_vehicle(session.kind, spec, team=team, team_color=paint, paint=paint,
                        title=title, label=texts.MIRROR_LABEL, arch_key=None)
    brain = make_brain(mirror_archetype(session.kind, paint), DEFAULT_SKILL, rng)
    return Bot(tank, brain, 0)


def make_pair(key, budget, rng):
    """Две одинаковые машины архетипа key: (союзник, враг). Сборка подбирается один раз,
    спецификации у машин отдельные, мозги получают одно и то же зерно."""
    arch = ARCHETYPES[key]
    values = fit_loadout(arch, budget, rng)
    seed = rng.random()
    ally = _make_bot(arch, key, values, PLAYER_TEAM, arch.ally_color, texts.TEAM_ALLY_TITLE, seed)
    enemy = _make_bot(arch, key, values, ENEMY_TEAM, arch.color, texts.TEAM_ENEMY_TITLE, seed)
    return ally, enemy


def _make_bot(arch, key, values, team, color, title_fmt, seed):
    spec = VEHICLE_TYPES[arch.kind].spec_cls.from_values(values, unbounded=True)
    tank = make_vehicle(arch.kind, spec, team=team, team_color=color, paint=color,
                        label=arch.name, emblem=arch.emblem, arch_key=key,
                        title=title_fmt.format(name=arch.name), vision_k=arch.vision_k)
    brain = make_brain(arch, DEFAULT_SKILL, random.Random(seed))
    return Bot(tank, brain, 0)