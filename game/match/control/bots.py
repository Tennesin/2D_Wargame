"""game/match/control/bots.py — кадр ботов: выбор цели, команда от мозга (бой или поиск), физика танка, выстрел."""
import random

from ai import PlanBudget, TerrainNavCache, BotContext, HazardBoard, TargetSelector
from ai.team.board import TeamBoard
from ai.team.intel import Intel
from ai.team.vision import FoggedFleet
from engine import VehicleCommand, PLAYER_TEAM, ENEMY_TEAM

PLANS_PER_FRAME = 2          # сколько путей A* можно построить за кадр на всех ботов

class BotController:
    def __init__(self, game_ctx, vision, rules):
        self.game_ctx = game_ctx
        self.fleet = game_ctx.fleet
        self.vision = vision
        self.budget = PlanBudget(PLANS_PER_FRAME)
        self.nav = TerrainNavCache(game_ctx.terrain)
        self.hazards = HazardBoard(game_ctx.effects, game_ctx.settings, game_ctx.fleet)
        self.selector = TargetSelector()
        ctx = BotContext(game_ctx.targets, game_ctx.terrain, game_ctx.walls,
                         game_ctx.fleet, self.budget, self.nav,
                         self.hazards, game_ctx.settings)
        teams = (PLAYER_TEAM, ENEMY_TEAM)
        self.boards = {team: TeamBoard(team) for team in teams}
        self.intel = {team: Intel(team, vision.boards[team], self.fleet, game_ctx.terrain,
                                  random.Random(),
                                  hint=lambda team=team: rules.interest_point(team, self.fleet))
                      for team in teams}
        self.ctxs = {team: ctx._replace(board=board,
                                        fleet=FoggedFleet(self.fleet, vision.boards[team],
                                                          lambda: vision.ai_blind))
                     for team, board in self.boards.items()}
        self._rr = 0

    def update(self, dt):
        self.budget.new_frame()
        blind = self.vision.ai_blind
        for team, board in self.boards.items():
            intel = self.intel[team]
            intel.tick(dt)
            intel.watch_artillery(self.game_ctx.effects.artillery_shells)
            if blind:
                vboard = self.vision.boards[team]
                points = vboard.known_points(self.fleet)
                board.update(self.fleet, vboard.known_enemies(self.fleet), intel.guess_center(points))
            else:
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
        brain = bot.brain
        previous = bot.target
        enemy = self.selector.pick(dt, bot, ctx.fleet.enemies_of(tank), ctx)

        if enemy is not None:
            if previous is not None and enemy is not previous:
                brain.on_target_changed()
            elif previous is None and bot.lost_s > 0.0:
                brain.on_target_found(bot.lost_s)
            bot.lost_s = 0.0
            return brain.think(dt, tank, enemy, ctx)

        if previous is not None:                          # цель была и пропала
            if previous.alive:
                brain.on_target_lost()                    # потеряли из виду
            else:
                brain.on_target_changed()                 # погибла
        if not self.vision.ai_blind:
            return VehicleCommand()                       # туман выключен и врагов нет: стоим
        bot.lost_s += dt
        point = self.intel[tank.team].target_for(bot, tank, brain.search_standoff(tank))
        return brain.search(dt, tank, point, ctx, bot.lost_s)