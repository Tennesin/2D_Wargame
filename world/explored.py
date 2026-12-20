"""world/explored.py — память разведанной местности команды (туман войны).
Картинка-сетка: чёрный пиксель = не исследовано, серый = команда там уже видела. Игровой логики нет."""
import math
import pygame
from pygame import gfxdraw

from engine import PX_PER_M, QUALITY

LIGHT_EXPLORED = (104, 110, 124)           # освещённость разведанного (умножается на картинку)

class ExploredMap:
    def __init__(self, width_m, length_m, cell_m=None):
        """cell_m None: размер ячейки и сглаживание берутся из профиля качества на момент создания."""
        if cell_m is None:
            cell_m = QUALITY.explored_cell_m
        self._smooth = QUALITY.explored_smooth
        self.cell_px = cell_m * PX_PER_M
        self.half_w = width_m * PX_PER_M / 2.0
        self.half_h = length_m * PX_PER_M / 2.0
        self.cols = max(1, math.ceil(width_m / cell_m))
        self.rows = max(1, math.ceil(length_m / cell_m))
        self.surface = pygame.Surface((self.cols, self.rows), 0, 32)
        self.surface.fill((0, 0, 0))

    def reveal(self, points):
        """Пометить разведанным многоугольник (мировые px), например веер обзора."""
        if len(points) < 3:
            return
        cp = self.cell_px
        if self._smooth:
            pts = [(round((x + self.half_w) / cp), round((y + self.half_h) / cp)) for x, y in points]
            gfxdraw.filled_polygon(self.surface, pts, LIGHT_EXPLORED)
            gfxdraw.aapolygon(self.surface, pts, LIGHT_EXPLORED)
            return
        grid = [((x + self.half_w) / cp, (y + self.half_h) / cp) for x, y in points]
        pygame.draw.polygon(self.surface, LIGHT_EXPLORED, grid)

    def is_explored(self, x, y):
        i = int((x + self.half_w) // self.cell_px)
        j = int((y + self.half_h) // self.cell_px)
        if 0 <= i < self.cols and 0 <= j < self.rows:
            return self.surface.get_at((i, j))[0] > 0
        return False