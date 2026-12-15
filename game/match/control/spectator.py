"""game/match/control/spectator.py — наблюдение за живыми союзниками после гибели игрока."""
from inputs import Action

DEATH_SCREEN_S = 3.0         # сколько секунд показывается экран смерти, прежде чем камера уйдёт к союзнику

class SpectatorController:
    def __init__(self, fleet, input_handler):
        self.fleet = fleet
        self.input = input_handler
        self.target = None            # за кем сейчас следит камера (None: не наблюдаем)
        self.count = 0                # сколько союзников живо (для подсказок и для Esc)
        self._dead_s = 0.0            # сколько секунд игрок мёртв
        self._last_xy = None          # где была прошлая цель: от неё ищем замену, если она погибла

    @property
    def active(self):
        return self.target is not None

    def update(self, dt):
        player = self.fleet.player
        if player.alive:
            self.target, self.count, self._dead_s, self._last_xy = None, 0, 0.0, None
            return

        self._dead_s += dt
        allies = self.fleet.allies_of(player)           # живые машины команды игрока, кроме него самого
        self.count = len(allies)
        if self._dead_s < DEATH_SCREEN_S or not allies:
            self.target = None
            return

        if self.target is None or self.target not in allies:
            # первый выбор или цель погибла: берём ближайшего к прежней точке (или к месту гибели игрока)
            x, y = self._last_xy or (player.x, player.y)
            self.target = min(allies, key=lambda t: (t.x - x) ** 2 + (t.y - y) ** 2)
        else:
            step = (int(self.input.was_pressed(Action.SPECTATE_NEXT))
                    - int(self.input.was_pressed(Action.SPECTATE_PREV)))
            if step:
                self.target = allies[(allies.index(self.target) + step) % len(allies)]
        self._last_xy = (self.target.x, self.target.y)

    def preload_points(self):
        """Точки, вокруг которых надо держать землю загруженной: все живые союзники (после гибели игрока)."""
        player = self.fleet.player
        if player.alive:
            return []
        return [(t.x, t.y) for t in self.fleet.allies_of(player)]