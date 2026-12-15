"""game/view/play_view.py — всё, что рисуется в партии: мир и поверх него интерфейс.
Порядок слоёв задан здесь одним списком вызовов."""
from ui import TankHud

from ..hud.bot_markers import BotMarkers
from ..hud.debug import DebugOverlay
from ..hud.inspector import HoverInspector
from ..hud.loot_pointers import RemainsPointers
from ..hud.round_overlay import RoundOverlay
from ..hud.spawn_warning import SpawnWarning
from ..hud.status import HudOverlay
from ..hud.stun_indicator import StunIndicator
from ..hud.artillery_warning import ArtilleryWarning
from .world_renderer import Renderer
from .loot_view import LootView

class PlayView:
    def __init__(self, world, clock, match, ammo_bar, upgrade_bar, tank_panel, notifier, settings):
        self.match = match
        self.ammo_bar = ammo_bar
        self.upgrade_bar = upgrade_bar
        self.tank_panel = tank_panel
        self.notifier = notifier

        ctx = match.ctx
        self.renderer = Renderer(world, ctx, wide=True)
        self.loot_view = LootView(match.loot)
        self.markers = BotMarkers(match.fleet, match.camera,
                                  focus=lambda: match.spectator.target or match.player)
        self.stun_indicator = StunIndicator(match.fleet, match.camera)
        self.warning = SpawnWarning(match.spawner, match.camera) if match.spawner is not None else None
        self.remains_pointers = RemainsPointers(match.loot, match.camera)
        self.artillery_warning = ArtilleryWarning(ctx.effects, match.camera)
        self.debug = DebugOverlay(clock=clock, ctx=ctx, camera_ctrl=match.camera_ctrl, tank=match.player,
                                  world=world, seed=match.seed, input_handler=match.input,
                                  modes=match.modes, spawner=match.spawner, loot=match.loot,
                                  ram=match.ram, show_fps=settings.show_fps)
        self.hud = HudOverlay(TankHud(), match.player, match.spectator)
        self.round_overlay = RoundOverlay(match.spawner, match.player) if match.spawner is not None else None
        self.inspector = HoverInspector(ctx, match.input, match.modes)

    def handle_hotkeys(self):
        """Клавиши, которые управляют только показом (сейчас: отладка)."""
        self.debug.handle_hotkeys()

    def draw(self, screen):
        m = self.match
        mouse = m.input.mouse_pos
        alive = m.player.alive
        points = m.spectator.preload_points()
        if points:
            self.renderer.set_anchors(points)
        else:
            self.renderer.set_anchor(m.player.x, m.player.y)

        self.renderer.draw(screen, m.camera, aim=m.combat.aim_info(),
                           ground_layer=self.loot_view.draw_ground)
        self.markers.draw(screen)
        self.stun_indicator.draw(screen)
        if self.warning is not None:
            self.warning.draw(screen)
        self.remains_pointers.draw(screen)
        self.artillery_warning.draw(screen)
        if alive:
            self.ammo_bar.draw(screen, mouse, m.player.ammo)
            self.upgrade_bar.draw(screen, mouse)
            self.tank_panel.draw(screen, mouse)
        self.debug.draw(screen)
        self.hud.draw(screen)
        if self.round_overlay is not None:
            self.round_overlay.draw(screen)
        self.inspector.draw(screen)
        self.notifier.draw(screen, m.camera)