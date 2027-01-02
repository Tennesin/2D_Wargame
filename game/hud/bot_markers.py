"""game/hud/bot_markers.py — значки ботов: над техникой в кадре и у края экрана."""
import math
import pygame

from ..config import BOT_MARKERS_ENABLED
from engine import PX_PER_M, get_text, clamp, FONT_SIZE_LABEL, hp_color
from ui import make_team_icon
from .colors import FILL, TEXT, ALLY_FILL, ALLY_TEXT
from .pointers import edge_point, marker_lift_px, avoid_map
from ..content import texts

EDGE_INSET = 24              # отступ значка от края экрана, px
ICON_SIZE = 20               # значок класса, px

BAR_W = 36                   # ширина полоски HP, px
BAR_H = 5                    # высота полоски HP, px
BAR_GAP = 3                  # зазор между значком и полоской
BAR_BG = (30, 33, 40)
BAR_BORDER = (10, 20, 50)
LABEL_OFFSET = 30            # на сколько подпись дистанции глубже значка, px

class BotMarkers:
    def __init__(self, fleet, camera, shape_of, focus=None, top_reserved=None, vision=None):
        """shape_of(tank) -> название формы значка; focus() -> чьими глазами смотрим."""
        self.fleet = fleet
        self.camera = camera
        self.shape_of = shape_of
        self.focus = focus
        self.top_reserved = top_reserved
        self.vision = vision
        self._icons = {}

    def _icon(self, tank, ally):
        key = (self.shape_of(tank), ally)
        icon = self._icons.get(key)
        if icon is None:
            icon = self._icons[key] = make_team_icon(key[0], ICON_SIZE, ALLY_FILL if ally else FILL)
        return icon

    def _top(self):
        """Выше этой линии (экранный y) значки не ставим: там баннер."""
        reserved = self.top_reserved() if self.top_reserved is not None else 0
        return EDGE_INSET if not reserved else max(EDGE_INSET, reserved + ICON_SIZE // 2 + 6)

    def draw(self, screen):
        if not BOT_MARKERS_ENABLED:
            return
        w, h = screen.get_size()
        cx, cy = w / 2.0, h / 2.0
        hx, hy = cx - EDGE_INSET, cy - EDGE_INSET
        zoom = self.camera.zoom
        top = self._top()
        viewer = self.focus() if self.focus is not None else self.fleet.player

        for bot in self.fleet.bots:
            t = bot.tank
            if not t.alive or t is viewer:       # наблюдаемый союзник без значка
                continue
            sx, sy = self.camera.world_to_screen(t.x, t.y)
            ally = t.team is viewer.team
            if not ally and self.vision is not None and not self.vision.vehicle_visible(t):
                self._draw_ghost(screen, t, w, h, top)
                continue
            icon = self._icon(t, ally)

            if abs(sx - cx) <= hx and top <= sy <= h - EDGE_INSET:
                my = max(sy - marker_lift_px(t, zoom), top)        # значок не заходит под баннер
                rect = icon.get_rect(center=(round(sx), round(my)))
                screen.blit(icon, rect)
                self._hp_bar(screen, sx, rect.bottom + BAR_GAP, t)
                continue

            # бот за экраном: значок у края и дистанция чуть глубже
            px, py, ang = edge_point(w, h, sx, sy, EDGE_INSET, top)
            px, py = avoid_map(w, px, py, ICON_SIZE, EDGE_INSET)
            ang = math.atan2(sy - py, sx - px)
            screen.blit(icon, icon.get_rect(center=(round(px), round(py))))

            dist_m = math.hypot(t.x - viewer.x, t.y - viewer.y) / PX_PER_M
            label = get_text(texts.DISTANCE_FMT.format(dist_m), FONT_SIZE_LABEL,
                             ALLY_TEXT if ally else TEXT)
            rect = label.get_rect(center=(round(px - math.cos(ang) * LABEL_OFFSET),
                                          round(py - math.sin(ang) * LABEL_OFFSET)))
            rect.clamp_ip(screen.get_rect())
            screen.blit(label, rect)

    def _draw_ghost(self, screen, tank, w, h, top):
        """Потерянный враг: бледный значок на месте, где его видели в последний раз, и «?» вместо здоровья."""
        found = self.vision.ghost(tank)
        if found is None:
            return
        s, fade = found
        sx, sy = self.camera.world_to_screen(s.x, s.y)
        if not (0 <= sx <= w and top <= sy <= h - EDGE_INSET):
            return
        icon = self._icon(tank, False).copy()
        icon.set_alpha(int(170 * max(0.0, fade)))
        rect = icon.get_rect(center=(round(sx), round(sy)))
        screen.blit(icon, rect)
        q = get_text("?", FONT_SIZE_LABEL, TEXT)
        q.set_alpha(int(220 * max(0.0, fade)))
        screen.blit(q, q.get_rect(midtop=(rect.centerx, rect.bottom + BAR_GAP)))

    @staticmethod
    def _hp_bar(screen, cx, top, tank):
        """Полоска здоровья: центр по cx, верхний край на top."""
        frac = clamp(tank.hp / tank.max_hp, 0.0, 1.0) if tank.max_hp > 0 else 0.0
        bar = pygame.Rect(0, 0, BAR_W, BAR_H)
        bar.midtop = (round(cx), round(top))
        pygame.draw.rect(screen, BAR_BG, bar)
        if frac > 0.0:
            fill = pygame.Rect(bar.x, bar.y, max(1, round(BAR_W * frac)), BAR_H)
            pygame.draw.rect(screen, hp_color(frac), fill)
        pygame.draw.rect(screen, BAR_BORDER, bar.inflate(2, 2), 1)