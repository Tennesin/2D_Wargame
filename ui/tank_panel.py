"""ui/tank_panel.py — единая панель танка в левом нижнем углу: здоровье, силуэт с гусеницами,
скорость, проходимость, перезарядка и снаряды. О танках не знает: все данные приходят снаружи."""
import math
from typing import NamedTuple
import pygame

from engine import clamp, fmt_num, get_text, hp_color, COLOR_GOOD, FONT_SIZE_LABEL
from .ammo_icons import make_ammo_icon
from .layout import SCREEN_MARGIN
from .plate import draw_plate
from .theme import BUTTON_COLORS, PANEL_BORDER, TEXT_COLOR, TEXT_DIM, SLIDER_BG_COLOR

PANEL_W = 256
PANEL_RADIUS = 8
PAD = 8
ROW_GAP = 6
HP_H = 20
BODY_H = 146
RELOAD_TEXT_H = 18             # строка с секундами над полоской
RELOAD_H = 8
SLOT_W = 60
SLOT_H = 46
SLOT_GAP = 4                   # между ячейками по вертикали
SLOT_COUNT = 3
COL_GAP = 6                    # между колонками: снаряды, силуэт, скорость
INFO_W = 56                    # колонка «скорость и проходимость»
PANEL_H = 2 * PAD + HP_H + ROW_GAP + BODY_H + RELOAD_TEXT_H + RELOAD_H

SILHOUETTE_BOX = (PANEL_W - 2 * PAD - SLOT_W - INFO_W - 2 * COL_GAP, BODY_H)

# --- модули на силуэте ---
MODULE_OK = "ok"
MODULE_BROKEN = "broken"
MODULE_REPAIR = "repair"
MODULE_RADIUS_M = 0.22
C_BROKEN = (225, 55, 45)
C_BROKEN_EDGE = (90, 15, 12)
C_REPAIR_BASE = (120, 100, 25)
C_REPAIR = (255, 215, 60)
C_REPAIR_EDGE = (90, 70, 10)

# --- снаряды ---
ICON_SIZE = (34, 18)
C_COMBAT = (255, 215, 70)
C_COMBAT_BG = (110, 92, 40)
LOCK_COLOR = (255, 150, 40)
C_LOADING = (200, 140, 50)
C_READY = (70, 140, 70)

# --- проходимость ---
TERRAIN_PLAIN = "plain"
TERRAIN_WATER = "water"
TERRAIN_MUD = "mud"
TERRAIN_COLORS = {TERRAIN_PLAIN: (200, 205, 212),
                  TERRAIN_WATER: (90, 170, 230),
                  TERRAIN_MUD: (160, 120, 75)}
SPEED_EDGE = (20, 22, 26)
SPEED_ICON = 34

# --- оглушение ---
STUN_RADIUS = 64
STUN_COLOR = (230, 40, 35)
STUN_MAX_ALPHA = 200
STUN_CURVE = 1.6
STUN_FADE_IN_S = 0.12
STUN_FADE_OUT_S = 0.3
STUN_PULSE_HZ = 2.0
STUN_PULSE_DEPTH = 0.25

class ModuleView(NamedTuple):
    rect: tuple                 # (u0, v0, u1, v1) в метрах корпуса
    state: str
    progress: float = 0.0

class AmmoSlot(NamedTuple):
    kind: object                # AmmoKind
    key: str                    # подпись клавиши ("" — не показывать)
    penetration: float          # пробитие, мм

def panel_rect(size):
    """Прямоугольник панели для окна size."""
    _, h = size
    return pygame.Rect(SCREEN_MARGIN, h - SCREEN_MARGIN - PANEL_H, PANEL_W, PANEL_H)

def _make_stun_glow():
    """Красное свечение в четырёх углах панели."""
    r = STUN_RADIUS
    quarter = pygame.Surface((r, r), pygame.SRCALPHA)
    for y in range(r):
        for x in range(r):
            d = math.hypot(x + 0.5, y + 0.5) / r
            if d < 1.0:
                alpha = round(STUN_MAX_ALPHA * (1.0 - d) ** STUN_CURVE)
                quarter.set_at((x, y), (*STUN_COLOR, alpha))

    w, h = PANEL_W, PANEL_H
    glow = pygame.Surface((w, h), pygame.SRCALPHA)
    glow.blit(quarter, (0, 0))
    glow.blit(pygame.transform.flip(quarter, True, False), (w - r, 0))
    glow.blit(pygame.transform.flip(quarter, False, True), (0, h - r))
    glow.blit(pygame.transform.flip(quarter, True, True), (w - r, h - r))

    mask = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=PANEL_RADIUS)
    glow.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    return glow

def _make_speed_icon(color):
    """Значок «>>»."""
    ss = 4
    size = SPEED_ICON
    big = pygame.Surface((size * ss, size * ss), pygame.SRCALPHA)
    w, h, th, gap = 11 * ss, 22 * ss, 5 * ss, 9 * ss
    x0 = (size * ss - (w + gap)) / 2.0
    y0 = (size * ss - h) / 2.0
    chevron = [(0, 0), (th, 0), (w, h / 2.0), (th, h), (0, h), (w - th, h / 2.0)]
    for dx in (0, gap):
        poly = [(x0 + dx + px, y0 + py) for px, py in chevron]
        pygame.draw.polygon(big, color, poly)
        pygame.draw.polygon(big, SPEED_EDGE, poly, ss)
    return pygame.transform.smoothscale(big, (size, size))

class TankPanel:
    def __init__(self):
        self.on_select = None           # функция(AmmoKind): клик по снаряду
        self.silhouette = None
        self.silhouette_pos = (0, 0)
        self.modules = ()

        self.hp = 0.0
        self.max_hp = 1.0
        self.reload_left = 0.0
        self.reload_total = 0.0
        self.speed_kmh = 0.0

        self.ammo_slots = ()
        self.ammo = None
        self.firing = False
        self.stun_left = 0.0
        self.lift_left = 0.0
        self.lift_total = 0.0
        self.terrain = TERRAIN_PLAIN
        self.speed_pct = 100

        self._ammo_icons = {}
        self._speed_icons = {}
        self._stun_glow = _make_stun_glow()
        self._stun_since = 0
        self._size = None
        self.update(pygame.display.get_surface().get_size())

    # ---------- раскладка ----------
    def update(self, size):
        if size != self._size:
            self._size = size
            self._relayout()

    def _relayout(self):
        self.rect = panel_rect(self._size)
        x, y = self.rect.x + PAD, self.rect.y + PAD
        inner = PANEL_W - 2 * PAD
        self.hp_bar = pygame.Rect(x, y, inner, HP_H)
        y += HP_H + ROW_GAP
        self.body = pygame.Rect(x, y, inner, BODY_H)
        self.slot_rects = [pygame.Rect(x, y + i * (SLOT_H + SLOT_GAP), SLOT_W, SLOT_H)
                           for i in range(SLOT_COUNT)]
        y += BODY_H + RELOAD_TEXT_H
        self.reload_bar = pygame.Rect(x, y, inner, RELOAD_H)
        self._place_silhouette()

    def _place_silhouette(self):
        if self.silhouette is None:
            return
        w, h = self.silhouette.surface.get_size()
        cx = self.body.x + SLOT_W + COL_GAP + SILHOUETTE_BOX[0] // 2
        self.silhouette_pos = (cx - w // 2, self.body.centery - h // 2)

    # ---------- данные ----------
    def set_silhouette(self, silhouette):
        self.silhouette = silhouette
        self._place_silhouette()

    def set_modules(self, modules):
        self.modules = modules

    def set_vitals(self, hp, max_hp, reload_left, reload_total, speed_kmh):
        self.hp, self.max_hp = hp, max_hp
        self.reload_left, self.reload_total = reload_left, reload_total
        self.speed_kmh = speed_kmh

    def set_ammo(self, slots, selected, firing):
        self.ammo_slots = slots
        self.ammo = selected
        self.firing = firing

    def set_lift(self, left, total):
        self.lift_left, self.lift_total = left, total

    def set_stun(self, seconds_left):
        if seconds_left > 0.0 and self.stun_left <= 0.0:
            self._stun_since = pygame.time.get_ticks()
        self.stun_left = seconds_left

    def set_terrain(self, kind, k):
        self.terrain = kind
        self.speed_pct = round(k * 100.0)

    # ---------- интерфейс слоя ----------
    def covers(self, pos):
        return self.rect.collidepoint(pos)

    def cancel_drag(self):
        pass

    def handle_event(self, event, mouse_pos):
        if event.type != pygame.MOUSEBUTTONDOWN or not self.rect.collidepoint(event.pos):
            return False
        if event.button == 1 and self.on_select is not None:
            for slot, rect in zip(self.ammo_slots, self.slot_rects):
                if rect.collidepoint(event.pos):
                    self.on_select(slot.kind)
                    break
        return True             # клики по панели не становятся выстрелом

    # ---------- рисование ----------
    def draw(self, screen, mouse_pos):
        draw_plate(screen, self.rect, alpha=205, radius=PANEL_RADIUS)
        self._draw_stun(screen)
        self._draw_hp(screen)
        if self.silhouette is not None:
            screen.blit(self.silhouette.surface, self.silhouette_pos)
            self._draw_modules(screen)
        self._draw_speed(screen)
        self._draw_reload(screen)
        self._draw_ammo(screen, mouse_pos)

    @staticmethod
    def _text(screen, text, size, color, **anchor):
        label = get_text(text, size, color)
        rect = label.get_rect(**anchor)
        screen.blit(get_text(text, size, (0, 0, 0)), rect.move(1, 1))
        screen.blit(label, rect)

    def _bar(self, screen, rect, frac, color, text):
        pygame.draw.rect(screen, SLIDER_BG_COLOR, rect, border_radius=4)
        if frac > 0.0:
            fill = pygame.Rect(rect.x, rect.y, max(2, int(rect.w * frac)), rect.h)
            pygame.draw.rect(screen, color, fill, border_radius=4)
        pygame.draw.rect(screen, PANEL_BORDER, rect, 1, border_radius=4)
        self._text(screen, text, FONT_SIZE_LABEL, TEXT_COLOR, center=rect.center)

    def _draw_hp(self, screen):
        frac = clamp(self.hp / self.max_hp, 0.0, 1.0) if self.max_hp > 0 else 0.0
        # цвет приглушаем, чтобы белый текст читался поверх полоски
        color = tuple(int(c * 0.65) for c in hp_color(frac))
        self._bar(screen, self.hp_bar, frac, color,
                  f"{fmt_num(self.hp)} / {fmt_num(self.max_hp)}")

    def _draw_reload(self, screen):
        ready = self.reload_left <= 0.0 or self.reload_total <= 0.0
        frac = 1.0 if ready else clamp(1.0 - self.reload_left / self.reload_total, 0.0, 1.0)
        bar = self.reload_bar
        pygame.draw.rect(screen, SLIDER_BG_COLOR, bar, border_radius=3)
        if frac > 0.0:
            fill = pygame.Rect(bar.x, bar.y, max(2, int(bar.w * frac)), bar.h)
            pygame.draw.rect(screen, C_READY if ready else C_LOADING, fill, border_radius=3)
        pygame.draw.rect(screen, PANEL_BORDER, bar, 1, border_radius=3)

        text = "–" if ready else f"{self.reload_left:.1f} с"
        self._text(screen, text, FONT_SIZE_LABEL, TEXT_COLOR, bottomright=(bar.right, bar.y - 1))

    def _draw_speed(self, screen):
        cx = self.body.right - INFO_W // 2
        self._text(screen, f"{abs(self.speed_kmh):.0f}", 28, TEXT_COLOR,
                   midtop=(cx, self.body.y + 6))
        unit = "назад" if self.speed_kmh < -0.5 else "км/ч"
        self._text(screen, unit, 14, TEXT_DIM, midtop=(cx, self.body.y + 40))

        icon = self._speed_icons.get(self.terrain)
        if icon is None:
            icon = self._speed_icons[self.terrain] = _make_speed_icon(TERRAIN_COLORS[self.terrain])
        screen.blit(icon, icon.get_rect(center=(cx, self.body.bottom - 42)))
        color = TEXT_DIM if self.terrain == TERRAIN_PLAIN else TERRAIN_COLORS[self.terrain]
        self._text(screen, f"{self.speed_pct}%", 14, color, midtop=(cx, self.body.bottom - 22))

    def _ammo_icon(self, kind):
        icon = self._ammo_icons.get(kind)
        if icon is None:
            icon = self._ammo_icons[kind] = make_ammo_icon(kind, ICON_SIZE)
        return icon

    def _draw_ammo(self, screen, mouse_pos):
        locked = self.reload_left > 0.0
        for slot, rect in zip(self.ammo_slots, self.slot_rects):
            selected = slot.kind is self.ammo
            blocked = locked and not selected
            if selected and self.firing:
                bg = C_COMBAT_BG
            elif blocked:
                bg = BUTTON_COLORS["disabled"]
            elif rect.collidepoint(mouse_pos):
                bg = BUTTON_COLORS["hover"]
            else:
                bg = BUTTON_COLORS["normal"]
            pygame.draw.rect(screen, bg, rect, border_radius=5)
            if selected:
                border = C_COMBAT if self.firing else COLOR_GOOD
                pygame.draw.rect(screen, border, rect, 3, border_radius=5)
            else:
                pygame.draw.rect(screen, PANEL_BORDER, rect, 1, border_radius=5)

            icon = self._ammo_icon(slot.kind)
            screen.blit(icon, icon.get_rect(center=(rect.centerx, rect.y + 17)))
            if slot.key:
                self._text(screen, slot.key, 12, TEXT_DIM, topright=(rect.right - 4, rect.y + 3))
            self._text(screen, f"{slot.penetration:.0f} мм", 14,
                       TEXT_DIM if blocked else TEXT_COLOR,
                       midbottom=(rect.centerx, rect.bottom - 3))
            if selected:
                self._draw_lock(screen, rect)

    def _draw_lock(self, screen, rect):
        """Подброс: стрелять нельзя."""
        if self.lift_left <= 0.0 or self.lift_total <= 0.0:
            return
        frac = clamp(self.lift_left / self.lift_total, 0.0, 1.0)
        inner = rect.inflate(-16, -16)
        pygame.draw.line(screen, LOCK_COLOR, inner.topleft, inner.bottomright, 3)
        pygame.draw.line(screen, LOCK_COLOR, inner.bottomleft, inner.topright, 3)
        pygame.draw.rect(screen, LOCK_COLOR, (rect.x + 3, rect.y + 2, round((rect.w - 6) * frac), 3))

    def _draw_stun(self, screen):
        if self.stun_left <= 0.0:
            return
        now = pygame.time.get_ticks()
        age = (now - self._stun_since) / 1000.0
        k = min(1.0, age / STUN_FADE_IN_S, self.stun_left / STUN_FADE_OUT_S)
        if k <= 0.0:
            return
        phase = 2.0 * math.pi * STUN_PULSE_HZ * now / 1000.0
        pulse = 1.0 - STUN_PULSE_DEPTH * (0.5 + 0.5 * math.sin(phase))
        self._stun_glow.set_alpha(round(255 * k * pulse))
        screen.blit(self._stun_glow, self.rect.topleft)

    def _draw_modules(self, screen):
        sil = self.silhouette
        ox, oy = self.silhouette_pos
        radius = max(1, round(MODULE_RADIUS_M * sil.px_per_m))
        for m in self.modules:
            if m.state == MODULE_OK:
                continue
            u0, v0, u1, v1 = m.rect
            x0, y0 = sil.hull_point(u0, v0)
            x1, y1 = sil.hull_point(u1, v1)
            left, top = round(ox + x0), round(oy + y0)
            r = pygame.Rect(left, top, max(1, round(ox + x1) - left), max(1, round(oy + y1) - top))
            if m.state == MODULE_BROKEN:
                pygame.draw.rect(screen, C_BROKEN, r, border_radius=radius)
                pygame.draw.rect(screen, C_BROKEN_EDGE, r, 1, border_radius=radius)
                continue
            pygame.draw.rect(screen, C_REPAIR_BASE, r, border_radius=radius)
            fill_h = round(r.h * clamp(m.progress, 0.0, 1.0))
            if fill_h > 0:
                old = screen.get_clip()
                screen.set_clip(pygame.Rect(r.x, r.bottom - fill_h, r.w, fill_h))
                pygame.draw.rect(screen, C_REPAIR, r, border_radius=radius)
                screen.set_clip(old)
            pygame.draw.rect(screen, C_REPAIR_EDGE, r, 1, border_radius=radius)