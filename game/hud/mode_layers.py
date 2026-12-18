"""game/hud/mode_layers.py — слои интерфейса, зависящие от режима партии."""
import math

from engine import get_text
from inputs import Action, key_label
from ui import UpgradeBar, TeamRoster
from ui.team_roster import TOP, ICON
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
LOW_TIME_S = 30              # с этого момента таймер красный
GO_SHOW_S = 1.0              # сколько секунд висит «В бой!»
EVENT_MAX = 5                # строк ленты событий одновременно
EVENT_LIFE_S = 6.0
EVENT_FADE_S = 1.0           # последние секунды строка гаснет
EVENT_LINE_H = 22
EVENT_X, EVENT_Y = 14, 40    # левый верхний угол ленты
EVENT_SIZE = 18

class ModeHud:
    """Базовый слой режима: ничего не рисует и не перехватывает мышь."""
    top_reserved = 0                # сколько px сверху занято баннером

    def __init__(self):
        self.input_layers = []      # слои для InputHandler (сверху вниз), если им нужна мышь
        self.ground_layer = None    # функция(screen, camera): что рисовать на земле под техникой

    def attach(self, match):
        """Сразу после создания Match: здесь доступны лут, спавнер, флот и правила."""

    def layout(self, size):
        """Каждый кадр: раскладка при смене размера окна."""

    def update(self, dt=0.0):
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

    def update(self, dt=0.0):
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
        self.input_layers = [self.roster]        # значки ловят мышь: под ними мир не реагирует
        self.link = None
        self.rules = None
        self.player = None
        self._events = []                        # [[текст, цвет, возраст], ...]
        self._player_alive = True

    def attach(self, match):
        self.rules = match.rules
        self.player = match.player
        self.link = TeamRosterLink(self.roster, match.fleet, match.spectator)
        match.fleet.on_removed = self._on_removed          # гибель ботов обеих команд
        # лента сообщений начинается под плашкой отряда, а не поверх неё
        match.ctx.notifier.feed_top = self.roster.banner_bottom + OUTCOME_FEED_GAP

    def layout(self, size):
        self.roster.layout(size)

    @property
    def top_reserved(self):
        return self.roster.banner_bottom

    def update(self, dt=0.0):
        self.link.update()
        if self._player_alive and not self.player.alive:
            self._player_alive = False
            self._say(texts.TEAM_EVENT_PLAYER, C_BAD)
        for event in self._events:
            event[2] += dt
        self._events = [e for e in self._events if e[2] < EVENT_LIFE_S]

    # ---------- лента событий ----------
    def _say(self, text, color):
        self._events.append([text, color, 0.0])
        del self._events[:-EVENT_MAX]

    def _on_removed(self, bots):
        """Колбэк Fleet.on_removed: кто только что выбыл."""
        team = self.player.team
        for bot in bots:
            ally = bot.tank.team is team
            fmt = texts.TEAM_EVENT_ALLY if ally else texts.TEAM_EVENT_FOE
            self._say(fmt.format(name=bot.tank.label), C_BAD if ally else C_GOOD)

    def _draw_events(self, screen):
        y = EVENT_Y
        for text, color, age in self._events:
            left = EVENT_LIFE_S - age
            alpha = 255 if left >= EVENT_FADE_S else int(255 * left / EVENT_FADE_S)
            if alpha > 0:
                for tint, shift in (((0, 0, 0), 1), (color, 0)):
                    surf = get_text(text, EVENT_SIZE, tint)
                    if alpha < 255:
                        surf = surf.copy()
                        surf.set_alpha(alpha)
                    screen.blit(surf, (EVENT_X + shift, y + shift))
            y += EVENT_LINE_H

    # ---------- рисование ----------
    def draw_ui(self, screen, mouse):
        self.roster.draw(screen)                 # рисуется и после гибели игрока: идёт наблюдение
        self._draw_clock(screen)
        self._draw_events(screen)
        self._draw_countdown(screen)
        self._draw_outcome(screen)
        self.roster.draw_tooltip(screen, mouse)  # карточка значка поверх остального

    @staticmethod
    def _shadowed(screen, text, size, color, center):
        shadow = get_text(text, size, (0, 0, 0))
        label = get_text(text, size, color)
        screen.blit(shadow, shadow.get_rect(center=(center[0] + 2, center[1] + 2)))
        screen.blit(label, label.get_rect(center=center))

    def _draw_clock(self, screen):
        left = math.ceil(self.rules.time_left)
        color = C_BAD if left <= LOW_TIME_S else (255, 255, 255)
        self._shadowed(screen, f"{left // 60}:{left % 60:02d}", 18, color,
                       (screen.get_width() // 2, TOP + ICON // 2))

    def _draw_countdown(self, screen):
        rules = self.rules
        if rules.outcome is not None:
            return
        cx = screen.get_width() // 2
        y = int(screen.get_height() * OUTCOME_Y_K)
        if rules.countdown_left > 0.0:
            self._shadowed(screen, texts.TEAM_READY, 24, C_DIM, (cx, y - 44))
            self._shadowed(screen, str(math.ceil(rules.countdown_left)), 64, C_GOOD, (cx, y + 8))
        elif rules.limit_s - rules.time_left < GO_SHOW_S:
            self._shadowed(screen, texts.TEAM_GO, 48, C_GOOD, (cx, y))

    def _draw_outcome(self, screen):
        """Исход боя остаётся на экране, пока игрок не нажмёт Esc."""
        outcome = self.rules.outcome
        if outcome is None:
            return
        by_time = self.rules.by_time
        text, color = {
            "win": (texts.TEAM_WIN_TIME if by_time else texts.TEAM_WIN, C_GOOD),
            "lose": (texts.TEAM_LOSE_TIME if by_time else texts.TEAM_LOSE, C_BAD),
            "draw": (texts.TEAM_DRAW_TIME if by_time else texts.TEAM_DRAW, C_DIM),
        }[outcome]
        hint = texts.TEAM_OUTCOME_HINT.format(key=key_label(Action.CANCEL))
        cx = screen.get_width() // 2
        y = int(screen.get_height() * OUTCOME_Y_K)
        self._shadowed(screen, text, 34, color, (cx, y))
        self._shadowed(screen, hint, 20, C_DIM, (cx, y + 40))

MODE_HUDS = {MODE_SURVIVAL: SurvivalHud, MODE_TEAM: TeamHud}

def make_mode_hud(mode_key):
    """Слои интерфейса для режима. Неизвестный режим: пустой набор (общая база рисуется всё равно)."""
    return MODE_HUDS.get(mode_key, ModeHud)()