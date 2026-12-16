"""game/scenes/stats.py — «Статистика» (из меню) и «Итоги боя» (после матча): таблицы на основе TableScene."""
from ui import Button
from .table_scene import TableScene, BTN_W, BTN_H
from ..content import texts
from ..content.stats_tables import career_items, result_items
from ..state.modes import MODE_SURVIVAL, MODE_TEAM

class StatsScene(TableScene):
    def __init__(self, career, on_back, on_quit, mode=MODE_SURVIVAL):
        self.career = career
        self.mode = mode
        self.mode_button = Button((0, 0, BTN_W, BTN_H), "")
        back = Button((0, 0, BTN_W, BTN_H), texts.BACK)
        super().__init__(self._title(), career_items(career, mode),
                         [(self.mode_button, self._switch), (back, on_back)], on_quit, on_back)
        self._sync()

    def _title(self):
        return texts.STATS_TITLE_MODE.format(mode=texts.MODE_RU[self.mode])

    def _other(self):
        return MODE_TEAM if self.mode == MODE_SURVIVAL else MODE_SURVIVAL

    def _sync(self):
        self.title = self._title()
        self.mode_button.label = texts.MODE_RU[self._other()]

    def _switch(self):
        self.mode = self._other()
        self.items = career_items(self.career, self.mode)
        self.scroll.offset = 0
        self._place_items()
        self._sync()

class ResultScene(TableScene):
    def __init__(self, stats, career, on_again, on_menu, on_quit):
        again = Button((0, 0, BTN_W, BTN_H), texts.RESULT_AGAIN)
        menu = Button((0, 0, BTN_W, BTN_H), texts.RESULT_TO_MENU)
        title = texts.RESULT_TITLE_MODE.format(mode=texts.MODE_RU.get(stats.mode, ""))
        super().__init__(title, result_items(stats, career),
                         [(again, on_again), (menu, on_menu)], on_quit, on_menu)