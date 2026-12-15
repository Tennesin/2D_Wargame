"""game/match/control/bots.py — кадр ботов: выбор цели, команда от мозга, физика танка, выстрел."""
from ai import PlanBudget, TerrainNavCache, BotContext, HazardBoard, Squad, TargetSelector
from engine import VehicleCommand

PLANS_PER_FRAME = 2          # сколько путей A* можно построить за кадр на всех ботов

class BotController:
    def __init__(self, game_ctx):
        self.game_ctx = game_ctx
        self.fleet = game_ctx.fleet
        self.budget = PlanBudget(PLANS_PER_FRAME)
        self.nav = TerrainNavCache(game_ctx.terrain)
        self.hazards = HazardBoard(game_ctx.effects, game_ctx.settings, game_ctx.fleet)
        self.squad = Squad()
        self.selector = TargetSelector()
        self.ctx = BotContext(game_ctx.targets, game_ctx.terrain, game_ctx.walls,
                              game_ctx.fleet, self.budget, self.nav,
                              self.hazards, game_ctx.settings)
        self.squad_ctx = self.ctx._replace(squad=self.squad)
        self._rr = 0

    def update(self, dt):
        self.budget.new_frame()
        player = self.fleet.player
        solo = player.alive and not self.fleet.allies_of(player)
        hunters = [b for b in self.fleet.bots if b.tank.team is not player.team] if solo else []
        self.squad.update(hunters, player)

        bots = list(self.fleet.bots)
        if bots:
            self._rr = (self._rr + 1) % len(bots)
            bots = bots[self._rr:] + bots[:self._rr]
        for bot in bots:
            tank = bot.tank
            if not tank.alive:
                continue
            if tank.tracks.broken and tank.tracks.repair_side is None:
                tank.start_repair()
            self.game_ctx.step_vehicle(tank, self._command(dt, bot, solo), dt)

    def _command(self, dt, bot, solo):
        tank = bot.tank
        hunter = solo and tank.team is not self.fleet.player.team
        ctx = self.squad_ctx if hunter else self.ctx
        previous = bot.target
        enemy = self.selector.pick(dt, bot, self.fleet.enemies_of(tank), ctx)
        if previous is not None and enemy is not previous:
            bot.brain.on_target_changed()
        if enemy is None:
            return VehicleCommand()
        return bot.brain.think(dt, tank, enemy, ctx)