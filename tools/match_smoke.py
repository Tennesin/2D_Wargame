"""tools/match_smoke.py — безголовый прогон партии: проверка, что рефакторинг ничего не сломал.
Запуск из корня проекта:
  python -m tools.match_smoke            (выживание)
  python -m tools.match_smoke team       (командный бой)
  python -m tools.match_smoke backdrop   (фон меню)"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from engine import PLAYER_TEAM, ENEMY_TEAM, WORLD
from inputs import InputHandler
from vehicles import make_vehicle
from world import Camera, build_natural
from game.hud.notifications import Notifier
from game.match.match import Match
from game.match.rules import make_rules
from game.state.modes import MODE_SURVIVAL, MODE_TEAM
from game.state.session import Session

SIZE = (1280, 720)
SECONDS = 120.0
TEAM_SIZE = 5
DT = 1.0 / 60.0
MIRROR_ATTRS = ("cost", "hp", "cal", "mass", "damage", "penetration", "reload", "v_max")

def check_survival(match, player):
    b = match.fleet.bots[0].tank
    assert player not in match.fleet.allies_of(b)
    assert match.fleet.enemies_of(b) == [player]
    assert all(t.team is ENEMY_TEAM for t in match.fleet.allies_of(b))

def check_team(match, player):
    fleet = match.fleet
    assert len(fleet.team_vehicles(PLAYER_TEAM)) == TEAM_SIZE
    assert len(fleet.team_vehicles(ENEMY_TEAM)) == TEAM_SIZE
    mirrors = [b.tank for b in fleet.bots if b.tank.arch_key is None]
    assert len(mirrors) == 1, "копия должна быть ровно одна"
    mirror = mirrors[0]
    assert mirror.team is ENEMY_TEAM and mirror.spec is not player.spec
    for attr in MIRROR_ATTRS:
        assert getattr(mirror.spec, attr) == getattr(player.spec, attr), attr

    def signature(team):
        return sorted((b.tank.arch_key, b.tank.spec.cost, b.tank.spec.hp)
                      for b in fleet.bots if b.tank.team is team and b.tank.arch_key is not None)

    assert signature(PLAYER_TEAM) == signature(ENEMY_TEAM), "команды несимметричны"

def run_match(mode):
    pygame.init()
    pygame.display.set_mode(SIZE)
    session = Session()
    session.mode_key = mode
    session.team_size = TEAM_SIZE
    session.settings.team_time_min = 1.0

    map_data = build_natural(1234, 500, 500)
    WORLD.set_size(map_data.width_m, map_data.length_m)
    camera = Camera(*SIZE)
    player = make_vehicle(session.kind, session.spec(), team=PLAYER_TEAM)
    inp = InputHandler()
    notifier = Notifier(player)
    match = Match(map_data, player, camera, inp, notifier, make_rules(session), session.settings)

    shots = {"n": 0}
    original = match.ctx.effects.spawn_shot

    def counted(shot, spec, tank=None):
        shots["n"] += 1
        return original(shot, spec, tank)

    match.ctx.effects.spawn_shot = counted

    if mode == MODE_TEAM:
        check_team(match, player)
        assert match.loot is None, "в командном бою не должно быть добычи"
        print("Командный бой: состав и копия проверены")

    checked = mode == MODE_TEAM
    for frame in range(int(SECONDS / DT)):
        player.hp = player.max_hp                      # игрок бессмертен: прогон не должен кончиться раньше времени
        inp.process_events()
        match.update(DT, SIZE)
        notifier.update(DT)
        if mode == MODE_TEAM and match.rules.countdown_left > 0.0:
            assert shots["n"] == 0, "выстрел во время отсчёта"
        if not checked and match.fleet.bots:
            check_survival(match, player)
            checked = True
        if frame % 600 == 0:
            rnd = match.spawner.round if match.spawner is not None else "-"
            print(f"t={frame * DT:5.1f}с раунд={rnd} ботов={len(match.fleet.bots)} "
                  f"выстрелов={shots['n']} исход={match.rules.outcome}")
    if mode == MODE_TEAM:
        assert match.rules.outcome is not None, "лимит времени не сработал"
    else:
        assert match.loot is not None, "в выживании пропала добыча"

    assert checked, "боты так и не появились"
    assert shots["n"] > 0, "никто не выстрелил"
    if mode == MODE_SURVIVAL:
        assert match.spawner.round >= 2, "раунды не сменяются"
    print("Проверка пройдена")
    pygame.quit()

def run_backdrop():
    pygame.init()
    pygame.display.set_mode(SIZE)
    from game.background import Backdrop
    backdrop = Backdrop(Session())
    for _ in backdrop.build_iter(SIZE):
        pass
    for _ in range(int(60.0 / DT)):
        backdrop.update(DT, SIZE)
    assert not backdrop.failed, "фон меню отключился из-за исключения (см. traceback выше)"
    print("Фон меню: проверка пройдена")
    pygame.quit()

if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "survival"
    if arg == "backdrop":
        run_backdrop()
    else:
        run_match(MODE_TEAM if arg == "team" else MODE_SURVIVAL)