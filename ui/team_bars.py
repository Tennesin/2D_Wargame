"""ui/team_bars.py — две полоски суммарного здоровья команд над плашкой отряда."""
import pygame

from engine import AlphaLayer, clamp, lerp_color

BAR_TOP = 8                  # отступ полосок от верхнего края окна, px
BAR_H = 12                   # высота полоски
CENTER_GAP = 6               # зазор между красной и синей полосками по центру
MAX_HALF_W = 340             # длина одной полоски при полном здоровье (на узком окне сжимается)
SIDE_MARGIN = 20             # минимальный отступ внешнего края полоски от края окна

STRIPE_W = 7                 # горизонтальная ширина штриха; промежуток между штрихами такой же
STRIPE_SPEED = 26.0          # скорость бега штрихов, px/с
STRIPE_WHITEN = 0.35         # насколько цвет штриха белее цвета полоски (0..1)
STRIPE_ALPHA = 95            # прозрачность штрихов (0..255)
EQUAL_EPS = 0.5              # разница суммарного HP меньше этого считается равенством

BAR_BG = (30, 33, 40)
BAR_BORDER = (10, 14, 20)

class TeamBars:
    def __init__(self):
        self.ally_hp = 0.0
        self.foe_hp = 0.0
        self.scale = 1.0         # HP, которому соответствует полная полоска
        self._alpha = AlphaLayer()

    def set_totals(self, ally_hp, foe_hp, scale):
        """Суммарное HP живых машин каждой команды и общий масштаб."""
        self.ally_hp, self.foe_hp, self.scale = ally_hp, foe_hp, max(scale, 1.0)

    @staticmethod
    def geometry(width):
        """(левая полоска, правая полоска) для окна шириной width."""
        cx = width // 2
        half = int(clamp(width // 2 - SIDE_MARGIN - CENTER_GAP // 2, 40, MAX_HALF_W))
        left = pygame.Rect(cx - CENTER_GAP // 2 - half, BAR_TOP, half, BAR_H)
        right = pygame.Rect(cx + CENTER_GAP // 2, BAR_TOP, half, BAR_H)
        return left, right

    def draw(self, screen, ally_color, foe_color):
        left, right = self.geometry(screen.get_width())

        diff = self.ally_hp - self.foe_hp
        ally_stripes = diff > -EQUAL_EPS         # своя команда не отстаёт
        foe_stripes = diff < EQUAL_EPS           # противник не отстаёт
        shift = (pygame.time.get_ticks() / 1000.0 * STRIPE_SPEED) % (2 * STRIPE_W)

        self._bar(screen, left, self.ally_hp, ally_color, ally_stripes, shift, True)
        self._bar(screen, right, self.foe_hp, foe_color, foe_stripes, shift, False)

    def _bar(self, screen, rect, hp, color, stripes, shift, anchor_right):
        """anchor_right: заливка прижата к правому краю (красная, центр справа от неё)."""
        frac = clamp(hp / self.scale, 0.0, 1.0)
        fill_w = round(rect.w * frac)
        if hp > 0.0 and fill_w < 1:
            fill_w = 1
        pygame.draw.rect(screen, BAR_BG, rect)
        if fill_w > 0:
            fx = rect.right - fill_w if anchor_right else rect.x
            fill = pygame.Rect(fx, rect.y, fill_w, rect.h)
            pygame.draw.rect(screen, color, fill)
            if stripes:
                self._draw_stripes(screen, rect, fill, color, shift, anchor_right)
        pygame.draw.rect(screen, BAR_BORDER, rect, 1)

    def _draw_stripes(self, screen, rect, fill, color, shift, anchor_right):
        layer = self._alpha.begin(fill.size)
        rgba = (*lerp_color(color, (255, 255, 255), STRIPE_WHITEN), STRIPE_ALPHA)
        h = fill.h
        period = 2 * STRIPE_W
        ox = rect.x - fill.x                     # координата x=0 полоски в системе слоя
        # красная полоска: штрихи едут вправо (к центру), синяя: влево
        x = -h - 2 * period + (shift if anchor_right else -shift)
        while x < rect.w + period:
            lx = x + ox
            if anchor_right:      # красная (левая) полоска: "/"
                pts = [(lx, h), (lx + STRIPE_W, h), (lx + STRIPE_W + h, 0), (lx + h, 0)]
            else:                 # синяя (правая) полоска: "\"
                pts = [(lx, 0), (lx + STRIPE_W, 0), (lx + STRIPE_W + h, h), (lx + h, h)]
            pygame.draw.polygon(layer, rgba, pts)
            x += period
        screen.blit(layer, fill.topleft)