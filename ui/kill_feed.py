"""ui/kill_feed.py — лента гибели: [значок убийцы] → [значок жертвы с крестом].
Об игре не знает: принимает готовые картинки."""
import pygame

from .team_icons import make_arrow_icon

KILL_ICON_PX = 26
X, Y = 14, 40                # левый верхний угол ленты
MAX_ROWS = 5
LIFE_S = 6.0
FADE_S = 1.0
GAP = 6
PAD = 4
ROW_GAP = 4

class KillFeed:
    def __init__(self):
        self._rows = []                           # [[поверхность строки, возраст], ...]
        self._arrow = make_arrow_icon(KILL_ICON_PX)

    def push(self, victim, killer=None):
        """victim, killer: готовые поверхности. killer=None: только жертва (убийцы нет)."""
        parts = ([killer, self._arrow] if killer is not None else []) + [victim]
        h = max(p.get_height() for p in parts) + 2 * PAD
        w = sum(p.get_width() for p in parts) + GAP * (len(parts) - 1) + 2 * PAD
        row = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.rect(row, (0, 0, 0, 110), row.get_rect(), border_radius=6)
        x = PAD
        for p in parts:
            row.blit(p, p.get_rect(midleft=(x, h // 2)))
            x += p.get_width() + GAP
        self._rows.append([row, 0.0])
        del self._rows[:-MAX_ROWS]

    def update(self, dt):
        for item in self._rows:
            item[1] += dt
        self._rows = [r for r in self._rows if r[1] < LIFE_S]

    def draw(self, screen, pos=(X, Y)):
        x, y = pos
        for row, age in self._rows:
            left = LIFE_S - age
            alpha = 255 if left >= FADE_S else max(0, int(255 * left / FADE_S))
            row.set_alpha(alpha)
            screen.blit(row, (x, y))
            y += row.get_height() + ROW_GAP