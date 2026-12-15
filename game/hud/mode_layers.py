"""game/hud/mode_layers.py — слои интерфейса, зависящие от режима партии."""
from engine import get_text
from inputs import Action, key_label
from ui import UpgradeBar, TeamRoster
from ..content import texts
from ..state.modes import MODE_SURVIVAL, MODE_TEAM
from ..view.loot_view import LootView
from .loot_pointers import RemainsPointers
from .round_overlay import RoundOverlay
from .spawn_warning import SpawnWarning
from .team_roster_link import TeamRosterLink
from .upgrade_link import UpgradeLink

C_GOOD = (110, 220, 110)
C_BAD = (240, 80, 70)
C_DIM = (170, 176, 186)
OUTCOME_FEED_GAP = 8         # зазор между плашкой отряда и лентой сообщений
OUTCOME_Y_K = 0.28           # на какой доле высоты окна стоит баннер исхода боя

class ModeHud:
    """Базовый слой режима: ничего не рисует и не перехватывает мышь."""

    def __init__(self):
        self.input_layers = []       # слои для InputHandler (сверху вниз), если им нужна мышь
        self.ground_layer = None     # функция(screen, camera): что рисовать на земле под техникой

    def attach(self, match):
        """Сразу после создания Match: здесь доступны лут, спавнер, флот и правила."""

    def layout(self, size):
        """Каждый кадр: раскладка при смене размера окна."""

    def update(self):
        """Каждый кадр после Match.update."""

    def draw_world(self, screen):
        """Указатели в мире (рисуются под основным интерфейсом)."""

    def draw_ui(self, screen, mouse):
        """Плашки режима (рисуются поверх основного интерфейса, под подсказкой и лентой)."""

# ==========================================
# ВЫЖИВАНИЕ
# ==========================================
class SurvivalHud(ModeHud):
    def __init__(self):
        super().__init__()
        self.upgrade_bar = UpgradeBar()
        self.input_layers = [self.upgrade_bar]
        self.player = None
        self.upgrade_link = None
        self.warning = None
        self.remains_pointers = None
        self.round_overlay = None

    def attach(self, match):
        self.player = match.player
        self.upgrade_link = UpgradeLink(self.upgrade_bar, match.loot)
        self.ground_layer = LootView(match.loot).draw_ground
        self.warning = SpawnWarning(match.spawner, match.camera)
        self.remains_pointers = RemainsPointers(match.loot, match.camera)
        self.round_overlay = RoundOverlay(match.spawner, match.player)

    def layout(self, size):
        self.upgrade_bar.update(size)

    def update(self):
        self.upgrade_link.update()

    def draw_world(self, screen):
        self.warning.draw(screen)
        self.remains_pointers.draw(screen)

    def draw_ui(self, screen, mouse):
        if self.player.alive:
            self.upgrade_bar.draw(screen, mouse)
        self.round_overlay.draw(screen)          # сама проверяет, жив ли игрок

# ==========================================
# КОМАНДНЫЙ БОЙ
# ==========================================
class TeamHud(ModeHud):
    def __init__(self):
        super().__init__()
        self.roster = TeamRoster()
        self.link = None
        self.rules = None

    def attach(self, match):
        self.rules = match.rules
        self.link = TeamRosterLink(self.roster, match.fleet)
        # лента сообщений начинается под плашкой отряда, а не поверх неё
        match.ctx.notifier.feed_top = self.roster.bottom + OUTCOME_FEED_GAP

    def update(self):
        self.link.update()

    def draw_ui(self, screen, mouse):
        self.roster.draw(screen)                 # рисуется и после гибели игрока: идёт наблюдение
        self._draw_outcome(screen)

    def _draw_outcome(self, screen):
        """Исход боя остаётся на экране, пока игрок не нажмёт Esc (раньше строка в ленте гасла за 3.5 с)."""
        outcome = self.rules.outcome
        if outcome is None:
            return
        text, color = {"win": (texts.TEAM_WIN, C_GOOD),
                       "lose": (texts.TEAM_LOSE, C_BAD),
                       "draw": (texts.TEAM_DRAW, C_DIM)}[outcome]
        hint = texts.TEAM_OUTCOME_HINT.format(key=key_label(Action.CANCEL))
        cx = screen.get_width() // 2
        y = int(screen.get_height() * OUTCOME_Y_K)
        for line, size, col, dy in ((text, 34, color, 0), (hint, 20, C_DIM, 40)):
            shadow = get_text(line, size, (0, 0, 0))
            label = get_text(line, size, col)
            screen.blit(shadow, shadow.get_rect(center=(cx + 2, y + dy + 2)))
            screen.blit(label, label.get_rect(center=(cx, y + dy)))

MODE_HUDS = {MODE_SURVIVAL: SurvivalHud, MODE_TEAM: TeamHud}

def make_mode_hud(mode_key):
    """Слои интерфейса для режима. Неизвестный режим: пустой набор (общая база рисуется всё равно)."""
    return MODE_HUDS.get(mode_key, ModeHud)()