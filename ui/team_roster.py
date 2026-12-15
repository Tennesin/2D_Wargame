"""ui/team_roster.py — плашка отряда по центру верхней границы экрана: слева красные значки, справа синие.
Под каждым значком полоска HP и (по желанию) полоска перезарядки. О танках не знает: данные приходят готовыми."""
from typing import NamedTuple, Optional

import pygame

from .team_icons import make_team_icon

ICON = 30                    # сторона значка
GAP = 8                      # зазор между значками одной команды
CENTER_GAP = 40              # пустое место между красной и синей командами
TOP = 10                     # отступ от верхнего края окна
BAR_GAP = 2
HP_H = 4
RELOAD_H = 3
DEAD_ALPHA = 70              # прозрачность значка выбывшей техники (0..255)

ALLY_COLOR = (230, 80, 70)
FOE_COLOR = (70, 150, 255)
HP_COLOR = (90, 200, 90)
RELOAD_COLOR = (240, 240, 240)
BAR_BG = (30, 33, 40)
BAR_BORDER = (10, 14, 20)

class RosterEntry(NamedTuple):
    shape: str                       # название формы значка (см. team_icons.SHAPES)
    alive: bool                      # False: значок затухает, полоски не рисуются
    hp: float                        # доля здоровья 0..1
    reload: Optional[float] = None   # доля готовности орудия 0..1 или None (полоска не показывается)

class TeamRoster:
    def __init__(self):
        self.allies = []             # [RosterEntry]: красные
        self.foes = []               # [RosterEntry]: синие
        self._icons = {}             # (форма, сторона, жива ли) -> поверхность

    @property
    def bottom(self):
        """Нижняя граница плашки: от неё лента сообщений начинает свои строки."""
        return TOP + ICON + BAR_GAP + HP_H + BAR_GAP + RELOAD_H

    def set_entries(self, allies, foes):
        self.allies = list(allies)
        self.foes = list(foes)

    def _icon(self, shape, ally, alive):
        key = (shape, ally, alive)
        icon = self._icons.get(key)
        if icon is None:
            icon = self._icons[key] = make_team_icon(
                shape, ICON, ALLY_COLOR if ally else FOE_COLOR, 255 if alive else DEAD_ALPHA)
        return icon

    def draw(self, screen):
        cx = screen.get_width() // 2
        half = CENTER_GAP // 2
        # индекс 0 стоит ближе всего к центру у обеих команд: слоты симметричны
        for i, entry in enumerate(self.allies):
            self._draw_entry(screen, entry, cx - half - ICON - i * (ICON + GAP), True)
        for i, entry in enumerate(self.foes):
            self._draw_entry(screen, entry, cx + half + i * (ICON + GAP), False)

    def _draw_entry(self, screen, entry, x, ally):
        screen.blit(self._icon(entry.shape, ally, entry.alive), (x, TOP))
        if not entry.alive:
            return
        y = TOP + ICON + BAR_GAP
        self._bar(screen, x, y, HP_H, entry.hp, HP_COLOR)
        if entry.reload is not None:
            self._bar(screen, x, y + HP_H + BAR_GAP, RELOAD_H, entry.reload, RELOAD_COLOR)

    @staticmethod
    def _bar(screen, x, y, h, frac, color):
        bg = pygame.Rect(x, y, ICON, h)
        pygame.draw.rect(screen, BAR_BG, bg)
        if frac > 0.0:
            pygame.draw.rect(screen, color, (x, y, max(1, round(ICON * frac)), h))
        pygame.draw.rect(screen, BAR_BORDER, bg, 1)