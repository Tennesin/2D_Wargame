"""game/view/fog_renderer.py — туман войны на экране."""
import math
import pygame

from engine import QUALITY, ACTIVE_MARGIN_PX
from world.explored import LIGHT_EXPLORED
from world.vision import blocker_points

LIGHT_VISIBLE = (255, 255, 255)

class FogRenderer:
    def __init__(self):
        self._small = None
        self._big = None
        self._tiny = None                            # буфер растушёвки
        self._k = None                               # во сколько раз карта освещённости меньше экрана

    def draw(self, screen, camera, vision):
        if not vision.fog_on:
            return
        k = QUALITY.fog_downscale
        glide, aa = QUALITY.fog_glide, QUALITY.fog_aa_fans
        w, h = screen.get_size()
        left, top = camera.origin_px()
        div = max(1, QUALITY.fog_soften_div)
        ox = left // (k * div) * div                 # начало кратно шагу растушёвки
        oy = top // (k * div) * div
        rx, ry = left - ox * k, top - oy * k
        sw = -(-(w // k + div + 2) // div) * div     # ширина тоже кратна div
        sh = -(-(h // k + div + 2) // div) * div
        if self._small is None or self._small.get_size() != (sw, sh) or self._k != k:
            self._k = k
            self._small = pygame.Surface((sw, sh), 0, 32)
            self._big = pygame.Surface((sw * k, sh * k), 0, 32)
        small, big = self._small, self._big

        z = camera.zoom / k
        x0, y0 = camera.screen_to_world(0, 0)
        x1, y1 = camera.screen_to_world(w, h)

        small.fill(LIGHT_EXPLORED)                   # за краем мира: как разведанное
        self._paste_explored(small, vision.explored, z, ox, oy, (x0, y0, x1, y1))
        partial = QUALITY.fog_partial_rocks
        zone = camera.world_rect(ACTIVE_MARGIN_PX)
        for fan, dx, dy in vision.board.live_fans(glide, zone):
            r = fan.radius
            cx, cy = fan.x + dx, fan.y + dy
            if cx + r < x0 or cx - r > x1 or cy + r < y0 or cy - r > y1:
                continue
            self._light(small, [((x + dx) * z - ox, (y + dy) * z - oy) for x, y in fan.points], aa)
            if partial:
                continue
            for obj in fan.seen:
                self._light(small, [(x * z - ox, y * z - oy) for x, y in blocker_points(obj)], aa)

        if QUALITY.fog_soften_div > 1:
            self._soften(small, QUALITY.fog_soften_div)

        pygame.transform.smoothscale(small, big.get_size(), big)
        screen.blit(big, (-rx, -ry), special_flags=pygame.BLEND_RGB_MULT)

    @staticmethod
    def _light(small, pts, aa):
        """Освещённая область."""
        pygame.draw.polygon(small, LIGHT_VISIBLE, pts)
        if aa:
            pygame.draw.aalines(small, LIGHT_VISIBLE, True, pts)

    def _soften(self, small, div):
        """Растушёвка границы обзора: уменьшаем маску в div раз и растягиваем обратно (без циклов)."""
        sw, sh = small.get_size()
        size = (max(1, sw // div), max(1, sh // div))
        if self._tiny is None or self._tiny.get_size() != size:
            self._tiny = pygame.Surface(size, 0, 32)
        pygame.transform.smoothscale(small, size, self._tiny)
        pygame.transform.smoothscale(self._tiny, (sw, sh), small)

    @staticmethod
    def _paste_explored(small, explored, z, ox, oy, view):
        """Видимый кусок памяти разведанного: масштабируется в карту освещённости (края ячеек сглаживаются)."""
        x0, y0, x1, y1 = view
        cp = explored.cell_px
        i0 = max(0, math.floor((x0 + explored.half_w) / cp) - 1)
        i1 = min(explored.cols - 1, math.floor((x1 + explored.half_w) / cp) + 1)
        j0 = max(0, math.floor((y0 + explored.half_h) / cp) - 1)
        j1 = min(explored.rows - 1, math.floor((y1 + explored.half_h) / cp) + 1)
        if i1 < i0 or j1 < j0:
            return
        crop = explored.surface.subsurface((i0, j0, i1 - i0 + 1, j1 - j0 + 1))
        ax, ay = -explored.half_w + i0 * cp, -explored.half_h + j0 * cp
        bx, by = -explored.half_w + (i1 + 1) * cp, -explored.half_h + (j1 + 1) * cp
        dx0, dy0 = round(ax * z - ox), round(ay * z - oy)
        dx1, dy1 = round(bx * z - ox), round(by * z - oy)
        size = (max(1, dx1 - dx0), max(1, dy1 - dy0))
        small.blit(pygame.transform.smoothscale(crop, size), (dx0, dy0))