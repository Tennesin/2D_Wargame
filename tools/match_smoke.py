"""tools/match_smoke.py — безголовый прогон партии: проверка, что рефакторинг ничего не сломал.
Запуск из корня проекта: python -m tools.match_smoke"""
import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame

from engine import Team, WORLD
from inputs import InputHandler
from vehicles import make_vehicle
from world import Camera, build_natural
from game.state.session import Session
from game.hud.notifications import Notifier
from game.match.match import Match

SIZE = (1280, 720)
SECONDS = 90.0

def main():
    pygame.init()
    pygame.display.set_mode(SIZE)
    assert Team.PLAYER is Team.BLUE and Team.BOTS is Team.RED

    session = Session()
    map_data = build_natural(1234, 500, 500)
    WORLD.set_size(map_data.width_m, map_data.length_m)
    camera = Camera(*SIZE)
    player = make_vehicle(session.kind, session.spec(), team=Team.BLUE)
    inp = InputHandler()
    notifier = Notifier(player)
    match = Match(map_data, player, camera, inp, notifier,
                  session.prefs, session.settings, on_exit=lambda: None)

    dt = 1.0 / 60.0
    checked = False
    for frame in range(int(SECONDS / dt)):
        inp.process_events()
        match.update(dt, SIZE)
        notifier.update(dt)

        bots = match.fleet.bots
        if bots and player.alive and not checked:
            b = bots[0].tank
            assert player not in match.fleet.allies_of(b)
            assert match.fleet.enemies_of(b) == [player]
            assert all(t.team is Team.RED for t in match.fleet.allies_of(b))
            assert all(t is not b for t in match.fleet.allies_of(b))
            checked = True
        if frame % 600 == 0:
            print(f"t={frame * dt:5.1f}с раунд={match.spawner.round} ботов={len(bots)} "
                  f"снарядов={len(match.ctx.effects.shells)} hp игрока={player.hp:.0f}")

    print("Проверка пройдена" if checked else "Боты так и не появились: проверка отношений не выполнена")
    pygame.quit()

if __name__ == "__main__":
    main()