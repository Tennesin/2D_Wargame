"""game/view/fog_renderer.py — туман войны на экране."""
import math
import pygame

from world.explored import LIGHT_EXPLORED
from world.vision import blocker_points

FOG_DOWNSCALE = 4                    # во сколько раз карта освещённости меньше экрана
LIGHT_VISIBLE = (255, 255, 255)

class FogRenderer:
    def __init__(self):
        self._small = None
        self._big = None

    def draw(self, screen, camera, vision):
        if not vision.fog_on:
            return
        k = FOG_DOWNSCALE
        w, h = screen.get_size()
        left, top = camera.origin_px()
        ox, oy = left // k, top // k                 # сетка привязана к мировым пикселям: края не «ползут» при движении
        rx, ry = left - ox * k, top - oy * k
        sw, sh = w // k + 3, h // k + 3
        if self._small is None or self._small.get_size() != (sw, sh):
            self._small = pygame.Surface((sw, sh), 0, 32)
            self._big = pygame.Surface((sw * k, sh * k), 0, 32)
        small, big = self._small, self._big

        z = camera.zoom / k
        x0, y0 = camera.screen_to_world(0, 0)
        x1, y1 = camera.screen_to_world(w, h)

        small.fill(LIGHT_EXPLORED)                   # за краем мира: как разведанное
        self._paste_explored(small, vision.explored, z, ox, oy, (x0, y0, x1, y1))
        for fan in vision.board.fans:
            r = fan.radius
            if fan.x + r < x0 or fan.x - r > x1 or fan.y + r < y0 or fan.y - r > y1:
                continue
            pygame.draw.polygon(small, LIGHT_VISIBLE,
                                [(x * z - ox, y * z - oy) for x, y in fan.points])
            for obj in fan.seen:
                pygame.draw.polygon(small, LIGHT_VISIBLE,
                                    [(x * z - ox, y * z - oy) for x, y in blocker_points(obj)])

        pygame.transform.smoothscale(small, big.get_size(), big)
        screen.blit(big, (-rx, -ry), special_flags=pygame.BLEND_RGB_MULT)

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