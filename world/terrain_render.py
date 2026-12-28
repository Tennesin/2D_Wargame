"""world/terrain_render.py — отрисовка естественных препятствий: вода и грязь (из сетки ландшафта), камни."""
import math
import time

import pygame

from engine import (
    CONCRETE_SIDE, OUTLINE_DARK, LRUCache, PX_PER_M, QUALITY,
    shrink_polygon, AlphaLayer, SOFT_SHADOW_RINGS, draw_soft_shadow
)
from .landscape import BLOCK_CELLS, L_GRASS, L_MUD, L_SHALLOWS, L_WATER, L_DEEP
from .terrain import ROCK

MIN_SCREEN_R = 1.5           # камни мельче этого радиуса (экранные px) не рисуем

SHALLOW_FILL = (124, 186, 198)
SHALLOW_FOAM = (206, 234, 238)
MID_FILL = (78, 152, 190)
MID_EDGE = (96, 168, 204)
DEEP_FILL = (44, 106, 158)
DEEP_EDGE = (34, 84, 130)

MUD_FILL = (108, 86, 58)
MUD_EDGE = (132, 112, 80)        # край грязи светлее: замедляет частично
MUD_CORE_FILL = (76, 58, 38)     # сердцевина темнее: полное замедление
MUD_CORE_EDGE = (92, 72, 48)

ROCK_SHADOW = (40, 62, 40)
ROCK_SHADOW_ALPHA = 190      # плотность мягкой тени камня («Визуал»)
ROCK_SIDE = CONCRETE_SIDE
ROCK_OUTLINE = OUTLINE_DARK
ROCK_TOP = (150, 150, 154)
ROCK_LIT = (178, 178, 182)
ROCK_FACET = (118, 118, 122)

# --- блоки воды ---
PAD = 4                      # клетки соседей по краю блока (контур и сердцевина грязи)
DETAIL_PX_M = (12.0, 20.0)   # выше этих «экранных px на метр» берётся следующая ступень детализации
FILL_LEVEL = 128             # порог заливки (0..255 после растяжения маски)
EDGE_LEVEL = 84              # порог кромки
EDGE_LEVEL_ROUND = 112       # после размытия переход шире, поэтому порог ближе к заливке
SMOOTH_IN = 150              # центр своей клетки не опускается ниже (выше FILL_LEVEL)
SMOOTH_OUT = 105             # центр чужой клетки не поднимается выше (ниже EDGE_LEVEL_ROUND)
BUILD_MS = 8.0               # сколько мс за кадр можно тратить на сборку блоков
BLOCK_CACHE = 500            # блоки базовой ступени
DETAIL_CACHE = 96            # подробные блоки (до 0.6 МБ каждый)
WATER_PRELOAD_MAX = 600      # сколько текстур воды предзагружать впрок за пределами экрана
GRAY = [(i, i, i) for i in range(256)]
_TO_255 = bytes.maketrans(b"\x01", b"\xff")

def _table(test):
    """Таблица для bytes.translate: уровень клетки -> 1, если клетка входит в слой."""
    return bytes(1 if test(v) else 0 for v in range(256))

_WET_ASCII = bytes(48 if v == L_GRASS else 49 for v in range(256))    # "0" / "1"
_MUD_ASCII = bytes(49 if v == L_MUD else 48 for v in range(256))
_FROM_ASCII = bytes.maketrans(b"01", b"\x00\x01")

LAYERS = (    # снизу вверх: (таблица, заливка, кромка)
    (_table(lambda v: v == L_MUD), MUD_FILL, MUD_EDGE),
    (_table(lambda v: v >= L_SHALLOWS), SHALLOW_FILL, SHALLOW_FOAM),
    (_table(lambda v: v >= L_WATER), MID_FILL, MID_EDGE),
    (_table(lambda v: v >= L_DEEP), DEEP_FILL, DEEP_EDGE),
)

def _window(grid, bx, by):
    """Уровни клеток блока плюс PAD клеток вокруг, одной строкой байт. За краем карты берётся
    ближайшая клетка (вода у границы не обрывается рамкой)."""
    n = BLOCK_CELLS + 2 * PAD
    i0 = bx * BLOCK_CELLS - PAD
    j0 = by * BLOCK_CELLS - PAD
    a, b = max(i0, 0), min(i0 + n, grid.cols)
    rows = []
    for j in range(j0, j0 + n):
        jj = min(max(j, 0), grid.rows - 1)
        seg = bytes(grid.data[jj * grid.cols + a: jj * grid.cols + b])
        rows.append(seg[:1] * (a - i0) + seg + seg[-1:] * (i0 + n - b))
    return b"".join(rows), n

def _mud_core(window, n):
    """Клетки грязи, вокруг которых в радиусе 2 клеток нет травы. Каждая строка окна
    превращается в число (бит на клетку), поэтому проверка идёт сдвигами, без цикла по клеткам."""
    segs = [window[j * n:(j + 1) * n] for j in range(n)]
    wet = [int(s.translate(_WET_ASCII), 2) for s in segs]
    near = [r & (r << 1) & (r >> 1) for r in wet]             # клетка и соседи слева и справа
    out = bytearray(n * n)
    for j in range(2, n - 2):
        row = (near[j] & (wet[j] << 2) & (wet[j] >> 2)
               & near[j - 1] & near[j + 1] & wet[j - 2] & wet[j + 2])
        row &= int(segs[j].translate(_MUD_ASCII), 2)
        if row:
            out[j * n:(j + 1) * n] = format(row, f"0{n}b").encode().translate(_FROM_ASCII)
    return bytes(out)

def _blur_line(line):
    """Размытие строки с весами 1-4-6-4-1 (сумма 16), края повторяются."""
    p = [line[0], line[0], *line, line[-1], line[-1]]
    return [a + 4 * b + 6 * c + 4 * d + e
            for a, b, c, d, e in zip(p, p[1:], p[2:], p[3:], p[4:])]

def _smooth_mask(bits, n):
    """Маска клеток 0/1 -> плавные значения 0..255 того же размера."""
    rows = [_blur_line(bits[j * n:(j + 1) * n]) for j in range(n)]    # по горизонтали
    out = bytearray(n * n)
    for i, column in enumerate(zip(*rows)):                           # по вертикали
        out[i::n] = bytes(v * 255 // 256 for v in _blur_line(column))
    for idx, inside in enumerate(bits):
        if inside:
            if out[idx] < SMOOTH_IN:
                out[idx] = SMOOTH_IN
        elif out[idx] > SMOOTH_OUT:
            out[idx] = SMOOTH_OUT
    return bytes(out)

def _upscale(bits, n, k, rounded):
    """Маска клеток -> растянутая картинка (k px на клетку) и сдвиг, при котором
    центры клеток встают точно на свои места."""
    values = _smooth_mask(bits, n) if rounded else bits.translate(_TO_255)
    small = pygame.image.frombuffer(values, (n, n), "P")
    small.set_palette(GRAY)
    side = (n - 1) * k
    big = pygame.transform.smoothscale(small.convert(), (side, side))
    return big, round(k / 2) - PAD * k

class TerrainRenderer:
    def __init__(self, wide=False):
        self.wide = wide
        self._steps = QUALITY.water_px
        self._round = QUALITY.water_round
        self._blocks = LRUCache(BLOCK_CACHE)         # базовая ступень
        self._detail = LRUCache(DETAIL_CACHE)        # подробные ступени
        self._scaled = LRUCache()
        self._zoom = None
        self._soft_shadows = QUALITY.soft_shadows
        self._shadow_layer = AlphaLayer()

    # ==========================================
    # ВОДА И ГРЯЗЬ
    # ==========================================
    @staticmethod
    def _visible_blocks(camera, size, grid):
        w, h = size
        x0, y0 = camera.screen_to_world(0, 0)
        x1, y1 = camera.screen_to_world(w, h)
        i0, i1, j0, j1 = grid.cell_range(x0, y0, x1, y1)
        if i1 < i0 or j1 < j0:
            return []
        return [(bx, by) for by in range(j0 // BLOCK_CELLS, j1 // BLOCK_CELLS + 1)
                for bx in range(i0 // BLOCK_CELLS, i1 // BLOCK_CELLS + 1)]

    def _step(self, zoom):
        """Пикселей на клетку для этого зума."""
        level = sum(PX_PER_M * zoom > t for t in DETAIL_PX_M)
        return self._steps[min(level, len(self._steps) - 1)]

    def _slot(self, bx, by, k):
        """(кэш, ключ) для блока ступени k."""
        if k == self._steps[0]:
            return self._blocks, (bx, by)
        return self._detail, (bx, by, k)

    def _build_block(self, grid, bx, by, k):
        """Текстура блока (BLOCK_CELLS*k px, с прозрачностью) или None, если в блоке только трава."""
        window, n = _window(grid, bx, by)
        if window.count(0) == len(window):
            return None
        side = BLOCK_CELLS * k
        out = pygame.Surface((side, side), pygame.SRCALPHA)
        out.fill((*SHALLOW_FOAM, 0))             # цвет «прозрачных» пикселей: без тёмной каймы при растяжении
        layers = [(window.translate(table), fill, edge) for table, fill, edge in LAYERS]
        layers.insert(1, (_mud_core(window, n), MUD_CORE_FILL, MUD_CORE_EDGE))    # над грязью, под водой
        edge_level = EDGE_LEVEL_ROUND if self._round else EDGE_LEVEL
        drawn = False
        for bits, fill, edge in layers:
            if 1 not in bits:
                continue
            big, off = _upscale(bits, n, k, self._round)
            for level, color in ((edge_level, edge), (FILL_LEVEL, fill)):
                mask = pygame.mask.from_threshold(big, (255, 255, 255, 255), (255 - level,) * 3 + (255,))
                layer = mask.to_surface(setcolor=(*color, 255), unsetcolor=(*color, 0))
                out.blit(layer, (off, off))
            drawn = True
        if not drawn:
            return None
        valid_w = min(BLOCK_CELLS, grid.cols - bx * BLOCK_CELLS) * k     # последний блок может быть неполным
        valid_h = min(BLOCK_CELLS, grid.rows - by * BLOCK_CELLS) * k
        if valid_w < side:
            out.fill((*SHALLOW_FOAM, 0), (valid_w, 0, side - valid_w, side))
        if valid_h < side:
            out.fill((*SHALLOW_FOAM, 0), (0, valid_h, side, side - valid_h))
        return out

    def _block_texture(self, grid, bx, by, k):
        """Текстура блока из кэша или свежесобранная."""
        cache, key = self._slot(bx, by, k)
        ver = grid.block_version(bx, by)
        entry = cache.get(key)
        if entry is not None and entry[0] == ver:
            return entry[1]
        tex = self._build_block(grid, bx, by, k)
        cache.put(key, (ver, tex))
        return tex

    def preload_iter(self, camera, size, terrain):
        """Строит блоки воды по одному, отдавая долю готовности 0..1."""
        grid = terrain.grid
        base = self._steps[0]
        visible = self._visible_blocks(camera, size, grid)
        blocks = visible
        if self.wide:
            nx = -(-grid.cols // BLOCK_CELLS)
            ny = -(-grid.rows // BLOCK_CELLS)
            self._blocks.limit = max(BLOCK_CACHE, nx * ny)    # в кэше должны поместиться все блоки карты
            seen = set(visible)
            block_px = BLOCK_CELLS * PX_PER_M
            cbx = (camera.x + grid.half_w_px) / block_px - 0.5
            cby = (camera.y + grid.half_h_px) / block_px - 0.5
            rest = [(bx, by) for by in range(ny) for bx in range(nx) if (bx, by) not in seen]
            rest.sort(key=lambda b: (b[0] - cbx) ** 2 + (b[1] - cby) ** 2)
            blocks = visible + rest
        total = max(1, len(blocks))
        textures = 0
        for n, (bx, by) in enumerate(blocks, 1):
            tex = self._block_texture(grid, bx, by, base)
            if self.wide and n > len(visible) and tex is not None:
                textures += 1
                if textures >= WATER_PRELOAD_MAX:              # запас памяти: дальше достроится в бою
                    break
            yield n / total
        k = self._step(camera.zoom)
        if k != base:                                          # сразу резкая картинка на старте
            for bx, by in visible:
                self._block_texture(grid, bx, by, k)
        yield 1.0

    def preload(self, camera, size, terrain):
        """Синхронно строит все видимые блоки."""
        for _ in self.preload_iter(camera, size, terrain):
            pass

    def _ready_entry(self, bx, by, k):
        """Что уже есть в кэше: нужная ступень, иначе базовая. (ступень, запись) или None."""
        for step in (k, self._steps[0]):
            cache, key = self._slot(bx, by, step)
            entry = cache.get(key)
            if entry is not None:
                return step, entry
        return None

    def _draw_water(self, screen, camera, grid):
        z = camera.zoom
        if z != self._zoom:                      # зум сменился: масштабированные блоки устарели
            self._zoom = z
            self._scaled.clear()
        k = self._step(z)
        span = BLOCK_CELLS * PX_PER_M * z
        size = max(1, math.ceil(span))
        left, top = camera.origin_px()
        deadline = time.perf_counter() + BUILD_MS / 1000.0
        built = 0
        blocks = self._visible_blocks(camera, screen.get_size(), grid)
        self._scaled.limit = len(blocks) + 12    # растянутые блоки крупные: лишние не храним
        for bx, by in blocks:
            ver = grid.block_version(bx, by)
            cache, key = self._slot(bx, by, k)
            entry = cache.get(key)
            if entry is not None and entry[0] == ver:
                tex, tag = entry[1], (ver, k)
            elif not built or time.perf_counter() < deadline:
                tex, tag = self._block_texture(grid, bx, by, k), (ver, k)
                built += 1
            else:                                # бюджет выбран: берём то, что есть
                ready = self._ready_entry(bx, by, k)
                if ready is None:
                    continue                     # появится на следующем кадре
                step, (old_ver, tex) = ready
                tag = (old_ver, step)
            if tex is None:
                continue
            cached = self._scaled.get((bx, by))
            if cached is None or cached[0] != tag:
                if camera.is_zooming:
                    surf = pygame.transform.scale(tex, (size, size))
                else:
                    surf = pygame.transform.smoothscale(tex, (size, size))
                    self._scaled.put((bx, by), (tag, surf))
            else:
                surf = cached[1]
            x = round((-grid.half_w_px + bx * BLOCK_CELLS * PX_PER_M) * z) - left
            y = round((-grid.half_h_px + by * BLOCK_CELLS * PX_PER_M) * z) - top
            screen.blit(surf, (x, y))

    # ==========================================
    # КАДР
    # ==========================================
    def draw(self, screen, camera, terrain, lit=None):
        self._draw_water(screen, camera, terrain.grid)

        w, h = screen.get_size()
        x0, y0 = camera.screen_to_world(0, 0)
        x1, y1 = camera.screen_to_world(w, h)
        z = camera.zoom
        for p in terrain.patches_in_rect(x0, y0, x1, y1):
            if p.kind is not ROCK:
                continue
            r = p.r_max * z
            if r < MIN_SCREEN_R:
                continue
            cx, cy = camera.world_to_screen(p.x, p.y)
            reach = r * 1.25 + 16
            if cx + reach < 0 or cx - reach > w or cy + reach < 0 or cy - reach > h:
                continue
            pts = [camera.world_to_screen(x, y) for x, y in p.pts]
            shadow = r >= 4 and (lit is None or lit([(p.x, p.y), *p.pts[::2]]))
            self._draw_rock(screen, pts, cx, cy, r, z, shadow)

    @staticmethod
    def _fill(screen, color, pts, aa):
        pygame.draw.polygon(screen, color, pts)
        if aa:
            pygame.draw.aalines(screen, color, True, pts)

    def _draw_rock(self, screen, pts, cx, cy, r, z, shadow):
        aa = QUALITY.rock_aa
        if shadow:                                                    # тень
            self._draw_rock_shadow(screen, pts, cx, cy, r, z, aa)
        self._fill(screen, ROCK_SIDE, pts, aa)                        # боковая грань

        off = -0.06 * r                                               # верхняя грань сдвинута к свету
        top = shrink_polygon(pts, cx, cy, 0.82, off, off)
        self._fill(screen, ROCK_TOP, top, aa)
        if r >= 10:                                                   # блик и грани
            lit = shrink_polygon(pts, cx, cy, 0.45, off * 2.0, off * 2.0)
            self._fill(screen, ROCK_LIT, lit, aa)
            for a, b in zip(top, lit):
                if aa:
                    pygame.draw.aaline(screen, ROCK_FACET, a, b)
                else:
                    pygame.draw.line(screen, ROCK_FACET, a, b, 1)
        if aa:
            pygame.draw.aalines(screen, ROCK_OUTLINE, True, pts)
        else:
            pygame.draw.polygon(screen, ROCK_OUTLINE, pts, 1)

    def _draw_rock_shadow(self, screen, pts, cx, cy, r, z, aa):
        dx, dy = r * 0.10, r * 0.14
        if not self._soft_shadows:
            self._fill(screen, ROCK_SHADOW, [(x + dx, y + dy) for x, y in pts], aa)
            return
        rings = []
        for pad_m, k in SOFT_SHADOW_RINGS:
            scale = max(0.0, 1.0 + pad_m * PX_PER_M * z / r)          # раздуваем от центра камня
            rings.append((k, [shrink_polygon(pts, cx, cy, scale, dx, dy)]))
        draw_soft_shadow(screen, self._shadow_layer, rings, ROCK_SHADOW, ROCK_SHADOW_ALPHA)