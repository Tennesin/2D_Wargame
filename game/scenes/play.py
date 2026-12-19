"""game/scenes/play.py — игровая сцена: связывает партию (match) с интерфейсом и отрисовкой.
Логики боя здесь нет: она в Match; рисование в PlayView. Сборка тяжёлая, поэтому она вынесена
в генератор load(): его по кусочкам выполняет LoadingScene."""
import pygame

from engine import PLAYER_TEAM, WORLD
from inputs import InputHandler, AMMO_HOTKEYS, key_label, Action
from ui import AmmoBar, TankPanel, SILHOUETTE_BOX, DELETE_BUTTON_COLORS, KillFeed
from vehicles import make_vehicle, AMMO_TYPES, RENDERERS, build_silhouette
from world import Camera, WorldGenerator

from ..content import texts
from ..hud.notifications import Notifier
from ..hud.mode_layers import make_mode_hud
from ..hud.tank_panel_link import TankPanelLink
from ..hud.kill_feed_link import KillFeedLink
from ..match.match import Match
from ..match.rules import make_rules
from ..view.play_view import PlayView
from ..editor import Dialog
from .base import Scene

class PlayScene(Scene):
    BACKGROUND = False
    FREE_BACKGROUND = True

    def __init__(self, seed, clock, session, on_result, on_quit):
        """session: настройки танка и выбранная карта."""
        self._forced_seed = seed
        self._clock = clock
        self.session = session
        self.on_quit = on_quit
        self._on_result = on_result
        self.career = session.career
        self._finished = False
        self._left = False
        self.pause = Dialog()

    def load(self):
        """Генератор загрузки для LoadingScene."""
        session = self.session

        yield 0.0, texts.LOADING_MAP
        self.map_data = session.make_map(self._forced_seed)
        self.seed = self.map_data.seed

        yield 0.30, texts.LOADING_BATTLE
        size = pygame.display.get_surface().get_size()
        WORLD.set_size(self.map_data.width_m, self.map_data.length_m)
        self.camera = Camera(*size)
        tank = make_vehicle(session.kind, session.spec(), team=PLAYER_TEAM)
        self.ammo_bar = AmmoBar([(kind, AMMO_TYPES[kind].code, key_label(action))
                                 for kind, action in zip(tank.spec.ammo_kinds, AMMO_HOTKEYS)],
                                tank.select_ammo)
        self.mode_hud = make_mode_hud(session.mode_key)
        self.tank_panel = TankPanel()
        renderer = RENDERERS[session.kind]()
        self.tank_panel.set_silhouette(build_silhouette(renderer, tank, SILHOUETTE_BOX))
        self.input = InputHandler([self.pause, *self.mode_hud.input_layers,
                                   self.tank_panel, self.ammo_bar])
        self.notifier = Notifier(tank)
        self.match = Match(self.map_data, tank, self.camera, self.input, self.notifier,
                           make_rules(session), session.settings)
        self.camera.center_on(*tank.hull_obb()[:2])
        self.mode_hud.attach(self.match)
        self.panel_link = TankPanelLink(self.tank_panel, tank, self.match.modes)
        self.kill_feed = KillFeed()
        self.kill_link = KillFeedLink(self.kill_feed, self.match.fleet)

        yield 0.55, texts.LOADING_SCENERY
        self.view = PlayView(WorldGenerator(self.seed), self._clock, self.match,
                             self.ammo_bar, self.tank_panel, self.notifier, session.settings,
                             self.mode_hud, self.kill_feed)
        self.view.renderer.set_anchor(tank.x, tank.y)
        for part in self.view.renderer.preload_iter(self.camera):
            yield 0.60 + 0.40 * part
        return self

    def _finish_match(self):
        """Итог партии уходит в накопленную статистику (один раз)."""
        if self._finished:
            return
        self._finished = True
        stats = self.match.stats
        stats.stop()
        stats.outcome = self.match.rules.final_outcome()
        stats.new_records = self.career.add_match(stats)

    def _on_escape(self):
        """Esc: по одному слою (итоги, боевой режим, окно выхода)."""
        m = self.match
        self.input.pop_world_clicks()                 # клики этого кадра не должны сработать после паузы
        if m.rules.outcome is not None:
            self._leave()                             # бой окончен: сразу итоги
            return
        if m.player.alive and m.modes.combat:
            m.modes.set_combat(False)
            return
        if not m.player.alive and m.spectator.count == 0:
            self._leave()                             # смотреть не на что: сразу итоги боя
            return
        ask = texts.PAUSE_ASK_TEAM if m.rules.final_outcome() == "lose" else texts.PAUSE_ASK
        self.pause.open(
            texts.PAUSE_TITLE, ask,
            [(texts.PAUSE_YES, self._leave, DELETE_BUTTON_COLORS, False),
             (texts.PAUSE_NO, None, None, False)],    # последняя кнопка = «Отмена»: на неё нажимает Esc
            default=1)                                # Enter нажимает «Нет», чтобы не выйти случайно

    def _leave(self):
        """Выход из партии: сначала итог, потом экран «Итоги боя»."""
        self._left = True
        self._finish_match()
        self._on_result(self.match.stats)

    def update(self, dt):
        self.input.process_events()
        if self._left:                                # вышли кнопкой «Да» внутри process_events
            return
        if self.input.quit_requested:
            self._finish_match()
            self.on_quit()
            return

        size = pygame.display.get_surface().get_size()   # актуально после изменения размера окна
        if 0 in size:                                    # окно свёрнуто
            return

        self.ammo_bar.update(size)
        self.mode_hud.layout(size)
        self.tank_panel.update(size)

        if self.pause.active:                  # пауза
            return
        if self.input.was_pressed(Action.CANCEL):
            self._on_escape()
            return                             # в этом кадре матч не обновляем
        if self.match.player.alive:
            self.view.handle_hotkeys()

        self.match.update(dt, size)
        self.kill_link.update()
        self.kill_feed.update(dt)
        self.mode_hud.update(dt)
        self.panel_link.update()
        if not self.match.player.alive:
            self.match.stats.stop()            # личные показатели после гибели не растут
        if self.match.is_over:
            self._finish_match()
        self.notifier.update(dt)

    def draw(self, screen):
        self.view.draw(screen)
        self.pause.draw(screen, self.input.mouse_pos)