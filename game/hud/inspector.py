"""game/hud/inspector.py — «Краткая сводка»: что под курсором."""
from engine import obb_distance_to_point
from ui import InfoCard
from world import ROCK

class HoverInspector:
    def __init__(self, ctx, input_handler, modes, vision=None):
        self.input = input_handler
        self.camera = ctx.camera
        self.modes = modes
        self.vision = vision
        self.fleet = ctx.fleet
        self.walls = ctx.walls
        self.terrain = ctx.terrain
        self.card = InfoCard()

    def _target(self):
        """Танк, стена, камень или None."""
        if not self.fleet.player.alive:
            return None
        if self.modes.combat:
            return None
        if not self.input.pointer_in_world:
            return None

        wx, wy = self.camera.screen_to_world(*self.input.mouse_pos)
        if self.vision is not None and not self.vision.explored_at(wx, wy):
            return None

        for tank in reversed(self.fleet.vehicles):
            if not tank.alive:
                continue
            if self.vision is not None and not self.vision.vehicle_visible(tank):
                continue
            if obb_distance_to_point(tank.hull_obb(), wx, wy) == 0.0:
                return tank
        wall = self.walls.pick(wx, wy)
        if wall is not None:
            return wall
        for patch in self.terrain.patches_near(wx, wy, 0.0):
            if patch.kind is ROCK and patch.contains(wx, wy):
                return patch
        return None                                    # вода и грязь не «объекты»: сводки нет

    def draw(self, screen):
        target = self._target()
        if target is None:
            return
        title, rows = target.describe()
        self.card.draw(screen, self.input.mouse_pos, title, rows)