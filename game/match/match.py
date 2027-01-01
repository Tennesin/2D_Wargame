"""game/match/match.py — одна партия: мир, техника, режимы, контроллеры и порядок кадра."""
from combat import EffectsSystem, TargetSet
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
from .control.vision import VisionController
from ..editor.mapio import load_walls

class Match:
    def __init__(self, map_data, player, camera, input_handler, notifier, rules, settings):
        self.map_data = map_data
        self.seed = map_data.seed
        self.camera = camera
        self.input = input_handler
        self.rules = rules
        self._death_handled = False

        # --- данные ---
        self.terrain = TerrainMap(map_data)
        self.walls = WallManager()
        load_walls(map_data, self.walls)
        self.fleet = Fleet(player)
        self.spectator = SpectatorController(self.fleet, input_handler)
        self.stats = MatchStats(player, rules.key)
        self.ctx = GameContext(
            camera=camera, terrain=self.terrain, walls=self.walls, fleet=self.fleet,
            effects=EffectsSystem(), targets=TargetSet(self.walls, self.terrain, self.fleet, WorldBoundary()),
            notifier=notifier, settings=settings, match_stats=self.stats
        )
        self.vision = VisionController(self.ctx, player.team)

        # --- контроллеры игрока ---
        self.modes = Modes(input_handler)
        self.modes.is_blocked = lambda: self.fleet.player.stunned
        self.camera_ctrl = CameraController(camera, input_handler)
        self.combat = CombatController(self.ctx, self.modes, self.vision)
        self.tank_ctrl = TankController(self.ctx, input_handler, self.modes)
        self.clicks = ClickRouter(input_handler, self.camera_ctrl, self.modes)

        # --- боты ---
        self.bot_ctrl = BotController(self.ctx, self.vision, self.rules)
        self.ram = RamController(self.ctx)
        self.ram.on_shake = self.camera_ctrl.add_shake
        self.loot = None                            # создаёт режим, которому нужна добыча
        self.fleet.on_destroyed = self.stats.on_enemy_destroyed

        self.rules.setup(self)                      # расстановка и привязка колбэков режима

    @property
    def player(self):
        return self.fleet.player

    @property
    def spawner(self):
        """Спавнер раундов (есть только у режимов с раундами, иначе None)."""
        return self.rules.spawner

    @property
    def is_over(self):
        """Партию пора записывать: решает режим."""
        return self.rules.is_finished(self.player)

    def update(self, dt, size):
        """Один кадр партии. size — актуальный размер окна (нужен камере)."""
        self.camera_ctrl.update_view(dt, size)

        if self.player.alive:
            if not self.rules.frozen:
                self.stats.on_time(dt)
            self.camera_ctrl.handle_hotkeys()
            self.camera_ctrl.follow(self.player, dt)
            self.modes.handle_hotkeys()
            self.tank_ctrl.handle_hotkeys()
            if self.loot is not None:
                self.loot.handle_hotkeys()

            self.clicks.update()
            self.tank_ctrl.update(dt, self.rules.frozen)
        else:
            self._handle_dead_input()

        self.rules.update(dt)
        if self.rules.outcome is not None:
            self.ctx.effects.shells.clear()
            self.ctx.effects.artillery_shells.clear()
        self.vision.update(dt)
        if not self.rules.frozen:
            self.bot_ctrl.update(dt)
            self.ram.update(dt)
        self.spectator.update(dt)
        if self.spectator.active:
            self.camera_ctrl.follow_spectate(self.spectator.target)
        elif self.player.alive:
            self.camera_ctrl.follow(self.player)
        self.combat.update(dt)
        if self.loot is not None:
            self.loot.update(dt)

    def _handle_dead_input(self):
        """Игрок мёртв."""
        if not self._death_handled:
            self._death_handled = True
            self.input.detach_ui()                  # бросить ползунок, стрельбу, вращение
            self.modes.set_combat(False)
            self.camera_ctrl.set_free(False)

        if self.spectator.active or self.camera_ctrl.free_camera:
            self.camera_ctrl.handle_hotkeys()       # L: свободная камера

        clicks = self.input.pop_world_clicks()      # очередь разбираем всегда, чтобы не копилась
        if self.camera_ctrl.free_camera:
            for button, pos in clicks:
                if button == 3:
                    self.camera_ctrl.begin_pan(pos)
            self.camera_ctrl.update_pan()