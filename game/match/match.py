"""game/match/match.py — одна партия: мир, техника, режимы, контроллеры и порядок кадра."""
from combat import EffectsSystem, TargetSet
from inputs import Action
from structures import WallManager
from world import TerrainMap, WorldBoundary

from .context import GameContext
from ..state.stats import MatchStats
from .fleet import Fleet
from .modes import Modes
from .control.bots import BotController
from .control.camera import CameraController
from .control.clicks import ClickRouter
from .control.hits import CombatController
from .control.player import TankController
from .control.ram import RamController
from .control.spectator import SpectatorController
from ..editor.mapio import load_walls
from .loot.controller import LootController

class Match:
    def __init__(self, map_data, player, camera, input_handler, notifier, rules, settings, on_exit):
        self.map_data = map_data
        self.seed = map_data.seed
        self.camera = camera
        self.input = input_handler
        self.rules = rules
        self._on_exit = on_exit
        self._death_handled = False

        # --- данные ---
        self.terrain = TerrainMap(map_data)
        self.walls = WallManager()
        self._load_walls(map_data)
        self.fleet = Fleet(player)
        self.spectator = SpectatorController(self.fleet, input_handler)
        self.stats = MatchStats(player)
        self.ctx = GameContext(
            camera=camera, terrain=self.terrain, walls=self.walls, fleet=self.fleet,
            effects=EffectsSystem(), targets=TargetSet(self.walls, self.terrain, self.fleet, WorldBoundary()),
            notifier=notifier, settings=settings, match_stats=self.stats
        )

        # --- контроллеры игрока ---
        self.modes = Modes(input_handler)
        self.modes.on_exit = on_exit
        self.modes.is_blocked = lambda: self.fleet.player.stunned
        self.camera_ctrl = CameraController(camera, input_handler)
        self.combat = CombatController(self.ctx, self.modes)
        self.tank_ctrl = TankController(self.ctx, input_handler, self.modes)
        self.clicks = ClickRouter(input_handler, self.camera_ctrl, self.modes)

        # --- боты ---
        self.bot_ctrl = BotController(self.ctx)
        self.ram = RamController(self.ctx)
        self.ram.on_shake = self.camera_ctrl.add_shake
        self.loot = LootController(self.ctx, input_handler)
        self.fleet.on_destroyed = self.stats.on_enemy_destroyed

        self.rules.setup(self)                      # расстановка и привязка колбэков режима

    def _load_walls(self, map_data):
        """Стены карты становятся обычными разрушаемыми стенами."""
        load_walls(map_data, self.walls)

    @property
    def player(self):
        return self.fleet.player

    @property
    def spawner(self):
        """Спавнер раундов (есть только у режимов с раундами, иначе None)."""
        return self.rules.spawner

    @property
    def is_over(self):
        """Партия окончена: игрок погиб или режим объявил исход."""
        return not self.player.alive or self.rules.outcome is not None

    def update(self, dt, size):
        """Один кадр партии. size — актуальный размер окна (нужен камере)."""
        self.camera_ctrl.update_view(dt, size)

        if self.player.alive:
            self.stats.on_time(dt)
            self.camera_ctrl.handle_hotkeys()
            self.camera_ctrl.follow(self.player, dt)
            self.modes.handle_hotkeys()
            self.tank_ctrl.handle_hotkeys()
            self.loot.handle_hotkeys()

            self.clicks.update()
            self.tank_ctrl.update(dt)
        else:
            self._handle_dead_input()

        self.rules.update(dt)
        self.bot_ctrl.update(dt)
        self.ram.update(dt)
        self.spectator.update(dt)
        if self.spectator.active:
            self.camera_ctrl.follow_spectate(self.spectator.target)
        else:
            self.camera_ctrl.follow(self.player)
        self.combat.update(dt)
        self.loot.update(dt)

    def _handle_dead_input(self):
        """Игрок мёртв: ввод принимается только для Esc (выход в меню)."""
        if not self._death_handled:
            self._death_handled = True
            self.input.detach_ui()                  # бросить ползунок, стрельбу, вращение; слои больше не слушают
            self.modes.set_combat(False)
            self.camera_ctrl.set_free(False)
        self.input.pop_world_clicks()               # накопившиеся клики выбрасываем
        if self.input.was_pressed(Action.CANCEL):
            self._on_exit()