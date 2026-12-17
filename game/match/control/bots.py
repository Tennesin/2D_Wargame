"""game/match/control/bots.py — кадр ботов: выбор цели, команда от мозга, физика танка, выстрел."""
from ai import PlanBudget, TerrainNavCache, BotContext, HazardBoard, TargetSelector
from ai.team.board import TeamBoard
from engine import VehicleCommand, PLAYER_TEAM, ENEMY_TEAM

PLANS_PER_FRAME = 2          # сколько путей A* можно построить за кадр на всех ботов

class BotController:
    def __init__(self, game_ctx):
        self.game_ctx = game_ctx
        self.fleet = game_ctx.fleet
        self.budget = PlanBudget(PLANS_PER_FRAME)
        self.nav = TerrainNavCache(game_ctx.terrain)
        self.hazards = HazardBoard(game_ctx.effects, game_ctx.settings, game_ctx.fleet)
        self.selector = TargetSelector()
        ctx = BotContext(game_ctx.targets, game_ctx.terrain, game_ctx.walls,
                         game_ctx.fleet, self.budget, self.nav,
                         self.hazards, game_ctx.settings)
        self.boards = {team: TeamBoard(team) for team in (PLAYER_TEAM, ENEMY_TEAM)}
        self.ctxs = {team: ctx._replace(board=board) for team, board in self.boards.items()}
        self._rr = 0

    def update(self, dt):
        self.budget.new_frame()
        for board in self.boards.values():
            board.update(self.fleet)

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
            self.game_ctx.step_vehicle(tank, self._command(dt, bot), dt)

    def _command(self, dt, bot):
        tank = bot.tank
        ctx = self.ctxs[tank.team]
        previous = bot.target
        enemy = self.selector.pick(dt, bot, self.fleet.enemies_of(tank), ctx)
        if previous is not None and enemy is not previous:
            bot.brain.on_target_changed()
        if enemy is None:
            return VehicleCommand()
        return bot.brain.think(dt, tank, enemy, ctx)