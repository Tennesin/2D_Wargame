"""game/match/control/vision.py — туман войны партии: доски команд, память разведанного и запросы для рисования."""
from ai.team.vision import VisionBoard
from engine import PLAYER_TEAM, ENEMY_TEAM, WORLD
from world.explored import ExploredMap

GHOST_S = 4.0            # сколько секунд на экране остаётся бледный значок «последняя позиция»
AI_FOG = True

class VisionController:
    def __init__(self, ctx, viewer_team=PLAYER_TEAM):
        self.settings = ctx.settings
        self.fleet = ctx.fleet
        self.viewer_team = viewer_team
        self.explored = ExploredMap(WORLD.width_m, WORLD.height_m)
        self.boards = {}
        for team in (PLAYER_TEAM, ENEMY_TEAM):
            mine = team is viewer_team
            self.boards[team] = VisionBoard(team, ctx.terrain, ctx.walls,
                                            self.explored if mine else None,
                                            interval=0.10 if mine else 0.20)
        self.board = self.boards[viewer_team]

    def update(self, dt):
        if not self.settings.fog_of_war:
            return
        self.board.update(dt, self.fleet)
        if AI_FOG:
            for board in self.boards.values():
                if board is not self.board:
                    board.update(dt, self.fleet)

    @property
    def ai_blind(self):
        """Боты видят только то, что видит их команда."""
        return AI_FOG and bool(self.settings.fog_of_war)

    # ---------- запросы для рисования ----------
    @property
    def fog_on(self):
        """Туман включён и есть чьими глазами смотреть (иначе показываем всё)."""
        return bool(self.settings.fog_of_war) and self.board.active

    def vehicle_visible(self, tank):
        return (not self.fog_on) or self.board.is_visible(tank)

    def point_visible(self, x, y, owner=None):
        """owner: техника, породившая эффект (своя команда видна всегда)."""
        if not self.fog_on:
            return True
        if owner is not None and owner.team is self.viewer_team:
            return True
        return self.board.sees_point(x, y)

    def area_visible(self, points):
        """Видна ли сейчас хоть одна из точек (для теней неподвижных объектов)."""
        if not self.fog_on:
            return True
        return any(self.board.sees_point(x, y) for x, y in points)

    def explored_at(self, x, y):
        return (not self.fog_on) or self.explored.is_explored(x, y)

    def known_hp(self, tank):
        """Здоровье, которое известно игроку: настоящее у видимых, последнее виденное у остальных."""
        if self.vehicle_visible(tank):
            return tank.hp
        s = self.board.last_seen.get(id(tank))
        return s.hp if s is not None else tank.max_hp

    def ghost(self, tank):
        """(наблюдение, прозрачность 1..0) для недавно потерянного врага или None."""
        if not self.fog_on:
            return None
        s = self.board.last_seen.get(id(tank))
        if s is None:
            return None
        age = self.board.clock - s.time
        return (s, 1.0 - age / GHOST_S) if age <= GHOST_S else None