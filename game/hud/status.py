"""game/hud/status.py — левый нижний угол (сводка танка) и крупные надписи по центру."""
from engine import get_text
from inputs import Action, key_label
from ui import make_team_icon, make_glyph, make_keycap, make_hint_row
from ui.team_roster import ALLY_COLOR
from ..content import texts
from .round_overlay import RoundOverlay
from .team_roster_link import team_shape

C_GOOD = (110, 220, 110)
C_BAD = (240, 80, 70)
C_DIM = (170, 176, 186)
OUTCOME_Y_K = 0.28           # на какой доле высоты окна стоит баннер исхода
ICON_PX = 26

class HudOverlay:
    """Сводка по танку и центральные надписи. Приоритет: исход, затем наблюдение, затем гибель."""

    def __init__(self, hud, tank, spectator=None, rules=None):
        self.hud = hud
        self.tank = tank
        self.spectator = spectator
        self.rules = rules
        self._esc = key_label(Action.CANCEL)
        self._rows = {}                      # готовые ряды значков

    # ---------- помощники ----------
    def _cached(self, key, build):
        row = self._rows.get(key)
        if row is None:
            row = self._rows[key] = build()
        return row

    def _esc_parts(self, glyph):
        return [make_keycap(self._esc), make_glyph(glyph, 22)]

    def _hint_row(self, glyph):
        return self._cached(("hint", glyph), lambda: make_hint_row(self._esc_parts(glyph)))

    def _escape_glyph(self):
        """"exit": Esc откроет вопрос о выходе. "results": Esc сразу ведёт к итогам
        (то же условие, что в PlayScene._on_escape)."""
        leaving = (self.rules is not None and self.rules.outcome is None
                   and self.spectator is not None and self.spectator.count > 0)
        return "exit" if leaving else "results"

    @staticmethod
    def _shadowed(screen, text, size, color, center):
        shadow = get_text(text, size, (0, 0, 0))
        label = get_text(text, size, color)
        screen.blit(shadow, shadow.get_rect(center=(center[0] + 2, center[1] + 2)))
        screen.blit(label, label.get_rect(center=center))

    # ---------- кадр ----------
    def draw(self, screen):
        spectating = self.spectator is not None and self.spectator.active
        if spectating:
            self.hud.draw(screen, self.spectator.target)
        elif self.tank.alive:
            self.hud.draw(screen, self.tank)

        outcome = self.rules.outcome if self.rules is not None else None
        if outcome is not None:
            self._draw_outcome(screen, outcome)
        elif not self.tank.alive:
            if spectating:
                self._draw_spectate(screen)
            else:
                self._draw_death(screen)

    def _draw_outcome(self, screen, outcome):
        text, color = {"win": (texts.TEAM_WIN, C_GOOD),
                       "lose": (texts.TEAM_LOSE, C_BAD),
                       "draw": (texts.TEAM_DRAW, C_DIM)}[outcome]
        cx = screen.get_width() // 2
        y = int(screen.get_height() * OUTCOME_Y_K)
        self._shadowed(screen, text, 48, color, (cx, y))
        next_y = y + 34
        if getattr(self.rules, "by_time", False):            # исход объявлен по времени: часы
            RoundOverlay._draw_clock(screen, cx, next_y + 10, 9, C_DIM)
            next_y += 30
        row = self._hint_row("results")
        screen.blit(row, row.get_rect(midtop=(cx, next_y)))

    def _draw_spectate(self, screen):
        sp = self.spectator
        shape = team_shape(sp.target, self.tank)
        many = sp.count > 1
        glyph = self._escape_glyph()

        def build():
            parts = [make_glyph("eye", 24), make_team_icon(shape, ICON_PX, ALLY_COLOR)]
            if many:
                parts += [10, make_keycap(make_glyph("left", 16)), make_keycap(make_glyph("right", 16))]
            parts += [10] + self._esc_parts(glyph)
            return make_hint_row(parts)

        row = self._cached(("spec", shape, many, glyph), build)
        w, h = screen.get_size()
        screen.blit(row, row.get_rect(midbottom=(w // 2, h - 30)))

    def _draw_death(self, screen):
        cx, cy = screen.get_width() // 2, screen.get_height() // 2
        self._shadowed(screen, texts.DEATH_TITLE, 48, (240, 80, 80), (cx, cy - 20))
        row = self._hint_row(self._escape_glyph())
        screen.blit(row, row.get_rect(midtop=(cx, cy + 14)))