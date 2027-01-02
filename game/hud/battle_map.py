"""game/hud/battle_map.py — мини-карта боя в правом верхнем углу: туман, техника,
последние позиции потерянных врагов и круг обзора."""
import copy
import pygame

from engine import PX_PER_M
from ui import make_team_icon
from ui.layout import SCREEN_MARGIN, LAYOUT_GAP
from world import preview_from_map
from .colors import FILL, ALLY_FILL
from .pointers import set_map_zone
from .team_roster_link import team_shape

MAP_SIDE = 220                  # большая сторона карты, px
ICON_SIZE = 12
FOG_MS = 100                    # туман пересчитываем 10 раз в секунду
GHOST_ALPHA = 110               # прозрачность значка потерянного врага
ROSTER_HALF_W = 330             # половина ширины верхнего баннера командного боя
WALL_COLOR = (70, 70, 76)
VIEW_COLOR = (255, 255, 255)
BORDER_COLOR = (70, 76, 86)
BORDER_W = 2

class BattleMap:
    persistent = True           # слой ввода остаётся и после гибели игрока

    def __init__(self, match):
        self.match = match
        md = match.map_data
        scale = MAP_SIDE / max(md.width_m, md.length_m)
        self.size = (max(1, round(md.width_m * scale)), max(1, round(md.length_m * scale)))
        self.k = scale / PX_PER_M                       # мировые px -> px мини-карты
        self.half_w, self.half_h = md.half_w_px, md.half_h_px
        self.rect = pygame.Rect((0, 0), self.size)

        bare = copy.copy(md)                            # стены рисуем сами: они разрушаются
        bare.walls = []
        self._terrain = pygame.transform.smoothscale(preview_from_map(bare), self.size)
        self._ground = self._terrain.copy()             # местность и живые стены
        self._image = self._terrain.copy()              # то же под туманом
        self._mask = pygame.Surface(self.size, 0, 32)
        self._walls_count = None
        self._next_fog = 0
        self._memory = {}                               # id(враг) -> (враг, x, y)
        self._icons = {}

    # ---------- координаты ----------
    def _local(self, x, y):
        """Мировая точка -> px внутри картинки карты."""
        return (x + self.half_w) * self.k, (y + self.half_h) * self.k

    def _screen(self, x, y):
        u, v = self._local(x, y)
        return round(self.rect.x + u), round(self.rect.y + v)

    def layout(self, size, top_reserved=0):
        """Каждый кадр. На узком окне карта опускается под баннер отряда."""
        w = size[0]
        top = SCREEN_MARGIN
        if top_reserved and w - SCREEN_MARGIN - self.size[0] < w // 2 + ROSTER_HALF_W:
            top = top_reserved + LAYOUT_GAP
        self.rect.topleft = (w - SCREEN_MARGIN - self.size[0], top)
        set_map_zone(self.rect)                         # указатели у края обходят карту

    # ---------- слои картинки ----------
    def _redraw_walls(self):
        walls = self.match.walls.items
        if len(walls) == self._walls_count:
            return
        self._walls_count = len(walls)
        self._ground.blit(self._terrain, (0, 0))
        for wall in walls:
            a = self._local(*wall.to_world(0.0, -wall.half_l_px))
            b = self._local(*wall.to_world(0.0, wall.half_l_px))
            width = max(1, round(wall.width_m * PX_PER_M * self.k))
            pygame.draw.line(self._ground, WALL_COLOR, a, b, width)

    def _redraw_fog(self):
        vision = self.match.vision
        self._image.blit(self._ground, (0, 0))
        if not vision.fog_on:
            return
        # чёрное: не разведано, серое: разведано, белое: видно сейчас
        pygame.transform.smoothscale(vision.explored.surface, self.size, self._mask)
        for fan, dx, dy in vision.board.live_fans():
            points = [self._local(x + dx, y + dy) for x, y in fan.points]
            pygame.draw.polygon(self._mask, (255, 255, 255), points)
        self._image.blit(self._mask, (0, 0), special_flags=pygame.BLEND_RGB_MULT)

    # ---------- кадр ----------
    def _remember_enemies(self):
        vision = self.match.vision
        team = self.match.player.team
        if vision.fog_on:
            for tank in self.match.fleet.vehicles:
                if not tank.alive or tank.team is team:
                    continue
                seen = vision.board.sighting(tank)      # где врага действительно видели
                if seen is not None:
                    self._memory[id(tank)] = (tank, seen.x, seen.y)
        self._memory = {key: m for key, m in self._memory.items() if m[0].alive}
        if vision.fog_on:
            self._memory = {key: (t, x, y) for key, (t, x, y) in self._memory.items()
                            if vision.vehicle_visible(t) or not vision.board.sees_point(x, y)
                            or vision.board.sighting(t) is not None
                            and vision.board.clock - vision.board.sighting(t).time < 2.0}

    def update(self):
        """Каждый кадр после Match.update."""
        self._remember_enemies()
        now = pygame.time.get_ticks()
        if now >= self._next_fog:
            self._next_fog = now + FOG_MS
            self._redraw_walls()
            self._redraw_fog()

    # ---------- рисование ----------
    def _icon(self, tank, ghost=False):
        ally = tank.team is self.match.player.team
        shape = team_shape(tank, self.match.player)
        key = (shape, ally, ghost)
        icon = self._icons.get(key)
        if icon is None:
            icon = self._icons[key] = make_team_icon(shape, ICON_SIZE, ALLY_FILL if ally else FILL,
                                                     GHOST_ALPHA if ghost else 255)
        return icon

    def _blit_icon(self, screen, icon, x, y):
        screen.blit(icon, icon.get_rect(center=self._screen(x, y)))

    def draw(self, screen):
        match = self.match
        vision = match.vision
        team = match.player.team
        screen.blit(self._image, self.rect)

        old_clip = screen.get_clip()
        screen.set_clip(self.rect)

        for tank, x, y in self._memory.values():
            if not vision.vehicle_visible(tank):
                self._blit_icon(screen, self._icon(tank, ghost=True), x, y)

        for tank in match.fleet.vehicles:
            if tank.alive and (tank.team is team or vision.vehicle_visible(tank)):
                self._blit_icon(screen, self._icon(tank), tank.x, tank.y)

        focus = match.spectator.target or match.player
        if focus.alive:
            radius = max(2, round(focus.vision_px * self.k))
            pygame.draw.circle(screen, VIEW_COLOR, self._screen(focus.x, focus.y), radius, 1)

        screen.set_clip(old_clip)
        pygame.draw.rect(screen, BORDER_COLOR, self.rect.inflate(2 * BORDER_W, 2 * BORDER_W), BORDER_W)

    # ---------- слой ввода: клик по карте не должен стать выстрелом ----------
    def covers(self, pos):
        return self.rect.collidepoint(pos)

    def cancel_drag(self):
        pass

    def handle_event(self, event, mouse_pos):
        return event.type == pygame.MOUSEBUTTONDOWN and self.covers(event.pos)