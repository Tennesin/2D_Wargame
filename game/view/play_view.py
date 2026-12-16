"""game/view/play_view.py — всё, что рисуется в партии."""
from ui import TankHud

from ..hud.artillery_warning import ArtilleryWarning
from ..hud.bot_markers import BotMarkers
from ..hud.debug import DebugOverlay
from ..hud.inspector import HoverInspector
from ..hud.status import HudOverlay
from ..hud.stun_indicator import StunIndicator
from ..hud.team_roster_link import team_shape
from .world_renderer import Renderer
from ..state.modes import MODE_TEAM

class PlayView:
    def __init__(self, world, clock, match, ammo_bar, tank_panel, notifier, settings, mode_hud):
        self.match = match
        self.ammo_bar = ammo_bar
        self.tank_panel = tank_panel
        self.notifier = notifier
        self.mode_hud = mode_hud

        ctx = match.ctx
        self.renderer = Renderer(world, ctx, wide=True)
        shape_of = None
        if match.rules.key == MODE_TEAM:
            shape_of = lambda tank: team_shape(tank, match.player)
        self.markers = BotMarkers(match.fleet, match.camera,
                                  focus=lambda: match.spectator.target or match.player,
                                  shape_of=shape_of)
        self.stun_indicator = StunIndicator(match.fleet, match.camera)
        self.artillery_warning = ArtilleryWarning(
            ctx.effects, match.camera,
            viewer=lambda: match.spectator.target or match.player,
            settings=ctx.settings)
        self.debug = DebugOverlay(clock=clock, ctx=ctx, camera_ctrl=match.camera_ctrl, tank=match.player,
                                  world=world, seed=match.seed, input_handler=match.input,
                                  modes=match.modes, spawner=match.spawner, loot=match.loot,
                                  ram=match.ram, show_fps=settings.show_fps)
        self.hud = HudOverlay(TankHud(), match.player, match.spectator, match.rules)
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

        # --- мир ---
        self.renderer.draw(screen, m.camera, aim=m.combat.aim_info(),
                           ground_layer=self.mode_hud.ground_layer)
        # --- общая база: указатели ---
        self.markers.draw(screen)
        self.stun_indicator.draw(screen)
        self.mode_hud.draw_world(screen)
        self.artillery_warning.draw(screen)
        # --- общая база: панели ---
        if alive:
            self.ammo_bar.draw(screen, mouse, m.player.ammo)
            self.tank_panel.draw(screen, mouse)
        self.debug.draw(screen)
        self.hud.draw(screen)
        # --- слои режима ---
        self.mode_hud.draw_ui(screen, mouse)
        # --- самый верх ---
        self.inspector.draw(screen)
        self.notifier.draw(screen, m.camera)