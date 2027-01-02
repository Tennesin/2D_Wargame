"""game/view/play_view.py — всё, что рисуется в партии."""
from ..hud.artillery_warning import ArtilleryWarning
from ..hud.bot_markers import BotMarkers
from ..hud.debug import DebugOverlay
from ..hud.inspector import HoverInspector
from ..hud.status import HudOverlay
from ..hud.stun_indicator import StunIndicator
from ..hud.team_roster_link import team_shape
from .world_renderer import Renderer
from .fog_renderer import FogRenderer

class PlayView:
    def __init__(self, world, clock, match, tank_panel,
                 notifier, settings, mode_hud, kill_feed, battle_map):
        self.match = match
        self.tank_panel = tank_panel
        self.notifier = notifier
        self.mode_hud = mode_hud
        self.kill_feed = kill_feed

        ctx = match.ctx
        self.renderer = Renderer(world, ctx, wide=True)
        top = lambda: mode_hud.top_reserved
        self.fog = FogRenderer()
        vision = match.vision
        self.markers = BotMarkers(match.fleet, match.camera,
                                  shape_of=lambda tank: team_shape(tank, match.player),
                                  focus=lambda: match.spectator.target or match.player,
                                  top_reserved=top, vision=vision)
        self.stun_indicator = StunIndicator(match.fleet, match.camera, vision)
        self.artillery_warning = ArtilleryWarning(
            ctx.effects, match.camera,
            viewer=lambda: match.spectator.target or match.player,
            settings=ctx.settings, top_reserved=top)
        self.debug = DebugOverlay(clock=clock, ctx=ctx, camera_ctrl=match.camera_ctrl, tank=match.player,
                                  world=world, seed=match.seed, input_handler=match.input,
                                  modes=match.modes, spawner=match.spawner, loot=match.loot,
                                  ram=match.ram, show_fps=settings.show_fps)
        self.hud = HudOverlay(match.player, match.spectator, match.rules)
        self.inspector = HoverInspector(ctx, match.input, match.modes, vision)
        notifier.visible = vision.point_visible
        notifier.known = vision.vehicle_visible
        self.battle_map = battle_map
        self.debug.map_rect = battle_map.rect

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
                           ground_layer=self.mode_hud.ground_layer, vision=m.vision)
        self.fog.draw(screen, m.camera, m.vision)
        # --- общая база: указатели ---
        self.markers.draw(screen)
        self.stun_indicator.draw(screen)
        self.mode_hud.draw_world(screen)
        self.artillery_warning.draw(screen)
        # --- общая база: панели ---
        if alive or m.spectator.active:
            self.tank_panel.draw(screen, mouse)
        self.debug.draw(screen)
        self.hud.draw(screen)
        self.kill_feed.draw(screen)
        self.battle_map.draw(screen)
        # --- слои режима ---
        self.mode_hud.draw_ui(screen, mouse)
        # --- самый верх ---
        self.inspector.draw(screen)
        self.notifier.draw(screen, m.camera)