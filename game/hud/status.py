"""game/hud/status.py — левый нижний угол: сводка по танку и экран смерти."""
from engine import get_text
from inputs import Action, key_label
from ..content import texts

class HudOverlay:
    """Сводка по танку и экран смерти. Подсказки и статусы над сводкой убраны: их заменит новая индикация."""

    def __init__(self, hud, tank, spectator=None):
        self.hud = hud
        self.tank = tank
        self.spectator = spectator
        self._k = {a: key_label(a) for a in Action}

    def draw(self, screen):
        spectating = self.spectator is not None and self.spectator.active
        if not spectating:
            self.hud.draw(screen, self.tank)
        if not self.tank.alive:
            if spectating:
                self._draw_spectate(screen)
            else:
                self._draw_death(screen)

    def _draw_spectate(self, screen):
        sp = self.spectator
        t = sp.target
        lines = [(texts.SPECTATE_TITLE.format(name=t.title or t.label), 26, (235, 235, 235))]
        if sp.count > 1:
            lines.append((texts.SPECTATE_SWITCH.format(prev=self._k[Action.SPECTATE_PREV],
                                                       next=self._k[Action.SPECTATE_NEXT]),
                          18, (170, 176, 186)))
        lines.append((texts.DEATH_HINT.format(key=self._k[Action.CANCEL]), 18, (170, 176, 186)))
        cx = screen.get_width() // 2
        y = screen.get_height() - 40 - 28 * len(lines)
        for text, size, color in lines:
            shadow = get_text(text, size, (0, 0, 0))
            label = get_text(text, size, color)
            screen.blit(shadow, shadow.get_rect(center=(cx + 1, y + 1)))
            screen.blit(label, label.get_rect(center=(cx, y)))
            y += 28

    def _draw_death(self, screen):
        cx, cy = screen.get_width() // 2, screen.get_height() // 2
        for text, size, color, dy in ((texts.DEATH_TITLE, 48, (240, 80, 80), -20),
                (texts.DEATH_HINT.format(key=self._k[Action.CANCEL]), 24, (230, 230, 230), 28)):
            shadow = get_text(text, size, (0, 0, 0))
            label = get_text(text, size, color)
            screen.blit(shadow, shadow.get_rect(center=(cx + 2, cy + dy + 2)))
            screen.blit(label, label.get_rect(center=(cx, cy + dy)))