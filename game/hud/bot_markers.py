"""game/hud/bot_markers.py — треугольники-указатели на ботов."""
import math
import pygame

from ..config import BOT_MARKERS_ENABLED
from engine import PX_PER_M, get_text, clamp, FONT_SIZE_LABEL, hp_color
from .colors import FILL, OUTLINE, TEXT, ALLY_FILL, ALLY_OUTLINE, ALLY_TEXT
from .pointers import edge_point, draw_triangle, marker_lift_px
from ..content import texts

EDGE_INSET = 24              # отступ указателя от края экрана, px
EDGE_SIZE = 13               # размер треугольника у края
ON_SIZE = 9                  # размер треугольника над видимым ботом

BAR_W = 36                   # ширина полоски HP, px
BAR_H = 5                    # высота полоски HP, px
BAR_GAP = 4                  # зазор между остриём треугольника и полоской
BAR_BG = (30, 33, 40)
BAR_BORDER = (10, 20, 50)

class BotMarkers:
    def __init__(self, fleet, camera, focus=None):
        self.fleet = fleet
        self.camera = camera
        self.focus = focus

    def draw(self, screen):
        if not BOT_MARKERS_ENABLED:
            return
        w, h = screen.get_size()
        cx, cy = w / 2.0, h / 2.0
        hx, hy = cx - EDGE_INSET, cy - EDGE_INSET
        zoom = self.camera.zoom
        player = self.focus() if self.focus is not None else self.fleet.player

        for bot in self.fleet.bots:
            t = bot.tank
            if not t.alive or t is player:       # при наблюдении сам наблюдаемый союзник без указателя
                continue
            sx, sy = self.camera.world_to_screen(t.x, t.y)

            ally = t.team is player.team
            if ally:
                fill, outline, text = ALLY_FILL, ALLY_OUTLINE, ALLY_TEXT
            else:
                fill, outline, text = FILL, OUTLINE, TEXT

            if abs(sx - cx) <= hx and abs(sy - cy) <= hy:
                # бот на экране: треугольник над танком, остриём вниз
                lift = marker_lift_px(t, zoom)
                mx, my = sx, sy - lift
                draw_triangle(screen, mx, my, math.pi / 2.0, ON_SIZE, fill, outline)
                self._hp_bar(screen, mx, my + ON_SIZE + BAR_GAP, t)  # полоска под остриём
                continue

            # бот за экраном: указатель на краю, остриё смотрит на бота (теперь и у союзников)
            px, py, ang = edge_point(w, h, sx, sy, EDGE_INSET)
            draw_triangle(screen, px, py, ang, EDGE_SIZE, fill, outline)

            # подпись с дистанцией от танка игрока, чуть глубже внутрь экрана
            dist_m = math.hypot(t.x - player.x, t.y - player.y) / PX_PER_M
            label = get_text(texts.DISTANCE_FMT.format(dist_m), FONT_SIZE_LABEL, text)
            off = EDGE_SIZE + 16
            lx = px - math.cos(ang) * off
            ly = py - math.sin(ang) * off
            rect = label.get_rect(center=(round(lx), round(ly)))
            rect.clamp_ip(screen.get_rect())
            screen.blit(label, rect)

    @staticmethod
    def _hp_bar(screen, cx, top, tank):
        """Полоска здоровья: центр по cx, верхний край на top. Без цифр, только заполнение."""
        frac = clamp(tank.hp / tank.max_hp, 0.0, 1.0) if tank.max_hp > 0 else 0.0
        color = hp_color(frac)

        bar = pygame.Rect(0, 0, BAR_W, BAR_H)
        bar.midtop = (round(cx), round(top))
        pygame.draw.rect(screen, BAR_BG, bar)
        if frac > 0.0:
            fill = pygame.Rect(bar.x, bar.y, max(1, round(BAR_W * frac)), BAR_H)
            pygame.draw.rect(screen, color, fill)
        pygame.draw.rect(screen, BAR_BORDER, bar.inflate(2, 2), 1)