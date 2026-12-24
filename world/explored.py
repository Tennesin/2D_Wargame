"""world/explored.py — память разведанной местности команды (туман войны).
Картинка-сетка: чёрный пиксель = не исследовано, серый = команда там уже видела. Игровой логики нет."""
import math
import pygame

from engine import PX_PER_M, QUALITY

LIGHT_EXPLORED = (104, 110, 124)           # освещённость разведанного (умножается на картинку)

class ExploredMap:
    def __init__(self, width_m, length_m, cell_m=None):
        """cell_m None: размер ячейки и сглаживание берутся из профиля качества на момент создания."""
        if cell_m is None:
            cell_m = QUALITY.explored_cell_m
        self._smooth = QUALITY.explored_smooth
        self._ss = max(1, int(QUALITY.explored_ss))
        self.cell_px = cell_m * PX_PER_M
        self.half_w = width_m * PX_PER_M / 2.0
        self.half_h = length_m * PX_PER_M / 2.0
        self.cols = max(1, math.ceil(width_m / cell_m))
        self.rows = max(1, math.ceil(length_m / cell_m))
        self.surface = pygame.Surface((self.cols, self.rows), 0, 32)
        self.surface.fill((0, 0, 0))
        self._buf = None                             # общий буфер суперсэмплинга

    def _to_grid(self, points):
        cp = self.cell_px
        return [((x + self.half_w) / cp, (y + self.half_h) / cp) for x, y in points]

    def reveal(self, points, extra=()):
        """Пометить разведанным многоугольник (мировые px), например веер обзора."""
        polys = [self._to_grid(p) for p in (points, *extra) if len(p) >= 3]
        if not polys:
            return
        if self._smooth:
            self._reveal_smooth(polys)
            return
        for grid in polys:
            pygame.draw.polygon(self.surface, LIGHT_EXPLORED, grid)

    def _reveal_smooth(self, polys):
        """Многоугольники рисуются в буфере в ss раз крупнее ячейки с дробными координатами,
        затем усредняются до размера ячеек (доля покрытия даёт честный серый на краю) и
        накладываются на память через MAX: уже разведанное никогда не темнеет."""
        xs = [p[0] for g in polys for p in g]
        ys = [p[1] for g in polys for p in g]
        x0 = max(0, math.floor(min(xs)) - 1)
        y0 = max(0, math.floor(min(ys)) - 1)
        x1 = min(self.cols, math.ceil(max(xs)) + 1)
        y1 = min(self.rows, math.ceil(max(ys)) + 1)
        w, h = x1 - x0, y1 - y0
        if w <= 0 or h <= 0:
            return
        ss = self._ss
        bw, bh = w * ss, h * ss
        buf = self._buf
        if buf is None or buf.get_width() < bw or buf.get_height() < bh:
            old_w, old_h = (0, 0) if buf is None else buf.get_size()
            buf = self._buf = pygame.Surface((max(bw, old_w), max(bh, old_h)), 0, 32)
        big = buf.subsurface((0, 0, bw, bh))
        big.fill((0, 0, 0))
        for grid in polys:
            pygame.draw.polygon(big, LIGHT_EXPLORED, [((gx - x0) * ss, (gy - y0) * ss) for gx, gy in grid])
        patch = pygame.transform.smoothscale(big, (w, h)) if ss > 1 else big
        self.surface.blit(patch, (x0, y0), special_flags=pygame.BLEND_RGB_MAX)

    def is_explored(self, x, y):
        i = int((x + self.half_w) // self.cell_px)
        j = int((y + self.half_h) // self.cell_px)
        if 0 <= i < self.cols and 0 <= j < self.rows:
            return self.surface.get_at((i, j))[0] > 0
        return False