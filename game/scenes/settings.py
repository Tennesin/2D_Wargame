"""game/scenes/settings.py — настройки: технические и игровые параметры.
Как и меню, сцена сама читает события (у неё нет InputHandler)."""
import pygame

from engine import get_text, QUALITY_KEYS
from ui import Button, Checkbox, SectionHeader, InfoText, ChoiceRow, make_param_row, draw_plate
from .base import Scene
from ..content import texts
from ..state.settings import FPS_CHOICES, ROUND_TIME, TEAM_TIME

TITLE_COLOR = (230, 230, 230)
TITLE_SIZE = 40

COL_W = 440
COL_GAP = 40
PLATE_PAD = 28
ROW_H = 44
ROW_GAP = 8
SECTION_GAP = 16
TITLE_BLOCK_H = 64
AFTER_GAP = 24
BTN_W, BTN_H = 212, 52
BTN_GAP = 16
BUTTON_FONT = 24
TWO_COLS_W = 2 * COL_W + COL_GAP

class SettingsScene(Scene):
    def __init__(self, settings, on_back, on_quit):
        self.settings = settings
        self.on_back = on_back
        self.on_quit = on_quit

        # --- технические ---
        self.tech_header = SectionHeader(texts.SETTINGS_TECH)
        self.fps_row = ChoiceRow("fps", texts.SETTINGS_FPS_LIMIT,
                                 [(n, str(n)) for n in FPS_CHOICES], settings.fps_limit)
        self.graphics_row = ChoiceRow("graphics", texts.SETTINGS_GRAPHICS,
                                      [(k, texts.GRAPHICS_RU[k]) for k in QUALITY_KEYS],
                                      settings.graphics)
        self.graphics_hint = InfoText(texts.SETTINGS_GRAPHICS_HINT)
        self.show_fps_box = Checkbox((0, 0, COL_W, ROW_H), texts.SETTINGS_SHOW_FPS,
                                     checked=settings.show_fps)

        # --- игра ---
        self.game_header = SectionHeader(texts.SETTINGS_GAME)
        self.round_row = make_param_row({"round": ROUND_TIME}, "round")
        self.round_row.set_value(settings.round_time_s)
        self.team_time_row = make_param_row({"team_time": TEAM_TIME}, "team_time")
        self.team_time_row.set_value(settings.team_time_min)
        self.rock_box = Checkbox((0, 0, COL_W, ROW_H), texts.SETTINGS_ROCK_HURTS,
                                 checked=settings.rock_hurts_tank)
        self.rock_hint = InfoText(texts.SETTINGS_ROCK_HURTS_HINT)
        self.ff_box = Checkbox((0, 0, COL_W, ROW_H), texts.SETTINGS_FRIENDLY_FIRE,
                               checked=settings.friendly_fire)
        self.ff_hint = InfoText(texts.SETTINGS_FRIENDLY_FIRE_HINT)
        self.fog_box = Checkbox((0, 0, COL_W, ROW_H), texts.SETTINGS_FOG, checked=settings.fog_of_war)
        self.fog_hint = InfoText(texts.SETTINGS_FOG_HINT)

        # (галочка, имя поля в GameSettings)
        self.toggles = [(self.show_fps_box, "show_fps"),
                        (self.rock_box, "rock_hurts_tank"),
                        (self.ff_box, "friendly_fire"),
                        (self.fog_box, "fog_of_war")]
        self.back_button = Button((0, 0, BTN_W, BTN_H), texts.BACK)
        self.save_button = Button((0, 0, BTN_W, BTN_H), texts.SETTINGS_SAVE)

        self._drag = None
        self._size = None
        self._title_pos = (0, 0)
        self._plate = pygame.Rect(0, 0, 0, 0)
        self._layout(pygame.display.get_surface().get_size())

    # ---------- раскладка ----------
    @staticmethod
    def _place_box(box, x, y):
        box.rect.topleft = (x, y)
        return y + ROW_H + ROW_GAP

    def _place_tech(self, x, y):
        """Технические настройки от высоты y. Возвращает нижнюю границу."""
        for item in (self.tech_header, self.fps_row, self.graphics_row, self.graphics_hint):
            item.layout(x, y, COL_W)
            y += item.height
        return self._place_box(self.show_fps_box, x, y)

    def _place_game(self, x, y):
        """Игровые настройки от высоты y. Возвращает нижнюю границу."""
        for item in (self.game_header, self.round_row, self.team_time_row):
            item.layout(x, y, COL_W)
            y += item.height
        for box, hint in ((self.rock_box, self.rock_hint),
                          (self.ff_box, self.ff_hint),
                          (self.fog_box, self.fog_hint)):
            y = self._place_box(box, x, y)
            hint.layout(x, y - ROW_GAP, COL_W)
            y += hint.height
        return y

    def _place(self, x, top, two_cols):
        """Раскладывает всё от высоты top. Возвращает общую высоту."""
        width = TWO_COLS_W if two_cols else COL_W
        self._title_pos = (x + width // 2, top + TITLE_BLOCK_H // 2)
        y = top + TITLE_BLOCK_H
        if two_cols:
            bottom = max(self._place_tech(x, y), self._place_game(x + COL_W + COL_GAP, y))
        else:
            bottom = self._place_game(x, self._place_tech(x, y) + SECTION_GAP)

        y = bottom + AFTER_GAP
        bx = x + (width - (2 * BTN_W + BTN_GAP)) // 2
        self.back_button.rect.topleft = (bx, y)
        self.save_button.rect.topleft = (bx + BTN_W + BTN_GAP, y)
        return y + BTN_H - top

    def _layout(self, size):
        """Две колонки, если влезают по ширине. Первый проход считает высоту, второй центрирует."""
        self._size = size
        w, h = size
        two_cols = w >= TWO_COLS_W + 2 * PLATE_PAD
        width = TWO_COLS_W if two_cols else COL_W
        x = (w - width) // 2
        total = self._place(x, 0, two_cols)
        top = max(20, (h - total) // 2)
        self._place(x, top, two_cols)
        self._plate = pygame.Rect(x - PLATE_PAD, top - 12, width + 2 * PLATE_PAD, total + 24)

    # ---------- логика ----------
    def _drag_to(self, mouse_x):
        row = self._drag
        if row is None or not row.slider.set_from_mouse(mouse_x):
            return
        if row is self.round_row:
            self.settings.round_time_s = row.value
        else:
            self.settings.team_time_min = row.value

    def _click(self, pos):
        """Клик по элементам настроек (кроме кнопок «Назад» и «Сохранить»)."""
        for row, attr in ((self.fps_row, "fps_limit"), (self.graphics_row, "graphics")):
            choice = row.hit(pos)
            if choice is not None:
                row.value = choice
                setattr(self.settings, attr, choice)
                return
        for row in (self.round_row, self.team_time_row):
            if row.hit_rect().collidepoint(pos):
                self._drag = row
                self._drag_to(pos[0])
                return
        for box, attr in self.toggles:
            if box.collidepoint(pos):
                value = not getattr(self.settings, attr)
                setattr(self.settings, attr, value)
                box.checked = value
                return

    def update(self, dt):
        size = pygame.display.get_surface().get_size()
        if 0 not in size and size != self._size:
            self._layout(size)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.on_quit()
                return
            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                self.on_back()
                return
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self.back_button.collidepoint(event.pos):
                    self.on_back()
                    return
                if self.save_button.collidepoint(event.pos):
                    self.settings.save()
                    continue
                self._click(event.pos)
            elif event.type == pygame.MOUSEMOTION:
                self._drag_to(event.pos[0])
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                self._drag = None
        self.save_button.enabled = not self.settings.is_saved()

    def draw(self, screen):
        draw_plate(screen, self._plate)
        title = get_text(texts.SETTINGS_TITLE, TITLE_SIZE, TITLE_COLOR)
        screen.blit(title, title.get_rect(center=self._title_pos))

        mouse = pygame.mouse.get_pos()
        for item in (self.tech_header, self.fps_row, self.graphics_row, self.graphics_hint,
                     self.show_fps_box, self.game_header, self.round_row, self.team_time_row,
                     self.rock_box, self.rock_hint, self.ff_box, self.ff_hint,
                     self.fog_box, self.fog_hint):
            item.draw(screen, mouse)
        self.back_button.draw(screen, mouse, font_size=BUTTON_FONT)
        self.save_button.draw(screen, mouse, font_size=BUTTON_FONT)