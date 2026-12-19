"""game/match/rules/survival.py — выживание: игрок в центре, группы ботов приходят раундами."""
from world import SpawnFinder
from ...state.modes import MODE_SURVIVAL
from ..rounds.spawner import BotSpawner
from ..loot.controller import LootController
from .base import GameRules

PLAYER_SEARCH_M = 40.0       # в каком радиусе от центра ищем место для танка игрока

class SurvivalRules(GameRules):
    key = MODE_SURVIVAL

    def __init__(self, prefs):
        self.prefs = prefs

    def setup(self, match):
        self._place_player(match)
        finder = SpawnFinder(match.terrain, blockers=[match.walls.blocks_obb, match.fleet.blocks_obb])
        self.spawner = BotSpawner(match.fleet, finder, match.camera, match.seed,
                                  self.prefs, match.ctx.settings)
        self.spawner.on_round_finished = match.stats.on_round_finished
        match.loot = LootController(match.ctx, match.input)
        match.fleet.on_removed = match.loot.on_bots_removed

    def is_finished(self, player):
        """Выживание заканчивается гибелью игрока."""
        return not player.alive

    @staticmethod
    def _place_player(match):
        """Игрок стартует в центре карты; если там занято (ручная карта), ищем ближайшее свободное место."""
        player = match.player
        finder = SpawnFinder(match.terrain, blockers=[match.walls.blocks_obb])
        spot = finder.find_near(player, 0.0, 0.0, PLAYER_SEARCH_M, heading=0.0)
        if spot is not None:
            player.place_at(spot)

    def interest_point(self, team, fleet):
        """Боты примерно знают, где игрок (точность задаёт Intel: чем дольше нет контакта, тем грубее)."""
        player = fleet.player
        if not player.alive or team is player.team:
            return None
        return player.x, player.y

    def update(self, dt):
        self.spawner.update(dt)