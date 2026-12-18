"""ui/team_roster.py — плашка отряда по центру верхней границы экрана: слева красные значки, справа синие."""
from typing import NamedTuple, Optional

import pygame

from .info_card import InfoCard
from .team_icons import make_team_icon, make_team_frame, FRAME_PAD
from .team_bars import TeamBars, BAR_TOP, BAR_H

ICON = 30                    # сторона значка
GAP = 8                      # зазор между значками одной команды
CENTER_GAP = 56              # пустое место между красной и синей командами
TOP = BAR_TOP + BAR_H + FRAME_PAD + 4
HP_GAP = 6                   # от значка до полоски HP (место под рамку)
BAR_GAP = 2                  # между полосками
HP_H = 4
RELOAD_H = 3
DEAD_ALPHA = 70              # прозрачность значка выбывшей техники (0..255)

ALLY_COLOR = (230, 80, 70)
FOE_COLOR = (70, 150, 255)
HP_COLOR = (90, 200, 90)
RELOAD_COLOR = (240, 240, 240)
BAR_BG = (30, 33, 40)
BAR_BORDER = (10, 14, 20)
FRAME_PLAYER = (240, 240, 240)       # рамка вокруг своего значка
FRAME_WATCHED = (255, 220, 80)       # рамка вокруг значка, за которым идёт наблюдение

BANNER_COLOR = (62, 40, 26)          # тёмно-коричневый
BANNER_EDGE = (28, 18, 10)
BANNER_PAD_X = 14                    # от края полосок до боковой стороны низа трапеции (и до значков)
BANNER_SLANT = 18                    # на сколько верх трапеции шире её низа с каждой стороны
BANNER_PAD_Y = 6                     # от полосок до низа трапеции
TRAP_BOTTOM = BAR_TOP + BAR_H + BANNER_PAD_Y
TOP = TRAP_BOTTOM + FRAME_PAD + 2    # верх значков (рамка игрока уходит вверх на FRAME_PAD)
ROW_PAD = 8                          # под полосками значков

class RosterEntry(NamedTuple):
    shape: str                       # название формы значка (см. team_icons.SHAPES)
    alive: bool                      # False: значок затухает, полоски не рисуются
    hp: float                        # доля здоровья 0..1
    reload: Optional[float] = None   # доля готовности орудия 0..1 или None (полоска не показывается)
    is_player: bool = False          # это танк игрока
    is_watched: bool = False         # за этим танком сейчас следит камера
    title: str = ""                  # заголовок карточки при наведении
    rows: tuple = ()                 # строки карточки: ((название, значение), ...)

class TeamRoster:
    persistent = True                # слой остаётся в InputHandler и после гибели игрока (наблюдение)

    def __init__(self):
        self.allies = []             # [RosterEntry]: красные
        self.foes = []               # [RosterEntry]: синие
        self._icons = {}             # (форма, сторона, жива ли) -> поверхность
        self._frames = {}            # (форма, цвет) -> поверхность
        self._card = InfoCard()
        self.bars = TeamBars()
        self._width = 0              # ширина окна: от неё зависит положение значков

    @property
    def bottom(self):
        """Нижняя граница плашки: от неё лента сообщений начинает свои строки."""
        return TOP + ICON + HP_GAP + HP_H + BAR_GAP + RELOAD_H

    @property
    def banner_bottom(self):
        """Нижняя граница всего баннера: от неё лента сообщений и указатели у края."""
        return self.bottom + ROW_PAD

    def _banner_rect(self):
        """Прямоугольный баннер со значками (продолжение трапеции). Ширина не зависит от числа живых."""
        n = max(len(self.allies), len(self.foes), 1)
        span = CENTER_GAP // 2 + n * ICON + (n - 1) * GAP
        hw = span + BANNER_PAD_X
        cx = self._width // 2
        return pygame.Rect(cx - hw, TRAP_BOTTOM - 1, 2 * hw, self.banner_bottom - TRAP_BOTTOM + 1)

    def _trap_points(self):
        left, right = self.bars.geometry(self._width)
        lo_l, lo_r = left.left - BANNER_PAD_X, right.right + BANNER_PAD_X
        return [(lo_l - BANNER_SLANT, 0), (lo_r + BANNER_SLANT, 0),
                (lo_r, TRAP_BOTTOM), (lo_l, TRAP_BOTTOM)]

    def _draw_banner(self, screen):
        pts = self._trap_points()
        pygame.draw.polygon(screen, BANNER_COLOR, pts)
        pygame.draw.polygon(screen, BANNER_EDGE, pts, 2)
        rect = self._banner_rect()
        pygame.draw.rect(screen, BANNER_COLOR, rect)              # перекрывает низ трапеции: баннеры слиты
        pygame.draw.line(screen, BANNER_EDGE, rect.topleft, rect.bottomleft, 2)
        pygame.draw.line(screen, BANNER_EDGE, rect.bottomleft, rect.bottomright, 2)
        pygame.draw.line(screen, BANNER_EDGE, rect.topright, rect.bottomright, 2)

    def set_entries(self, allies, foes):
        self.allies = list(allies)
        self.foes = list(foes)

    def set_hp_totals(self, ally_hp, foe_hp, scale):
        """Суммарное здоровье команд для полосок над значками."""
        self.bars.set_totals(ally_hp, foe_hp, scale)

    def layout(self, size):
        self._width = size[0]

    # ---------- геометрия ----------
    def _slots(self):
        """[(x значка, запись, красный ли)]. Индекс 0 стоит ближе всего к центру у обеих команд."""
        cx = self._width // 2
        half = CENTER_GAP // 2
        slots = [(cx - half - ICON - i * (ICON + GAP), e, True) for i, e in enumerate(self.allies)]
        slots += [(cx + half + i * (ICON + GAP), e, False) for i, e in enumerate(self.foes)]
        return slots

    def _rect(self, x):
        """Область значка вместе с полосками под ним: она ловит мышь."""
        return pygame.Rect(x, TOP, ICON, self.bottom - TOP)

    def _hovered(self, pos):
        for x, entry, _ in self._slots():
            if self._rect(x).collidepoint(pos):
                return entry
        return None

    # ---------- интерфейс слоя (чтобы мир под значками не ловил мышь и не показывал свою сводку) ----------
    def covers(self, pos):
        if self._hovered(pos) is not None:
            return True
        if self._width <= 0:
            return False
        pts = self._trap_points()
        top_rect = pygame.Rect(pts[0][0], 0, pts[1][0] - pts[0][0], TRAP_BOTTOM)
        return top_rect.collidepoint(pos) or self._banner_rect().collidepoint(pos)

    def cancel_drag(self):
        pass

    def handle_event(self, event, mouse_pos):
        return event.type == pygame.MOUSEBUTTONDOWN and self.covers(event.pos)

    # ---------- рисование ----------
    def _icon(self, shape, ally, alive):
        key = (shape, ally, alive)
        icon = self._icons.get(key)
        if icon is None:
            icon = self._icons[key] = make_team_icon(
                shape, ICON, ALLY_COLOR if ally else FOE_COLOR, 255 if alive else DEAD_ALPHA)
        return icon

    def _frame(self, shape, color):
        key = (shape, color)
        frame = self._frames.get(key)
        if frame is None:
            frame = self._frames[key] = make_team_frame(shape, ICON, color)
        return frame

    def draw(self, screen):
        self._width = screen.get_width()
        self._draw_banner(screen)
        self.bars.draw(screen, ALLY_COLOR, FOE_COLOR)
        for x, entry, ally in self._slots():
            self._draw_entry(screen, entry, x, ally)

    def draw_tooltip(self, screen, mouse_pos):
        """Карточка наведённого значка. Рисуется последней, чтобы её не перекрывали баннеры."""
        entry = self._hovered(mouse_pos)
        if entry is not None and entry.title:
            self._card.draw(screen, mouse_pos, entry.title, entry.rows)

    def _draw_entry(self, screen, entry, x, ally):
        screen.blit(self._icon(entry.shape, ally, entry.alive), (x, TOP))
        if not entry.alive:
            return
        color = FRAME_WATCHED if entry.is_watched else (FRAME_PLAYER if entry.is_player else None)
        if color is not None:
            screen.blit(self._frame(entry.shape, color), (x - FRAME_PAD, TOP - FRAME_PAD))
        y = TOP + ICON + HP_GAP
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