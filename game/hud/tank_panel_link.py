"""game/hud/tank_panel_link.py — связка панели танка с игрой. Показывает игрока,
а после его гибели наблюдаемого союзника."""
from engine import VehicleKind
from inputs import AMMO_HOTKEYS, key_label
from ui import (AmmoSlot, ModuleView, MODULE_OK, MODULE_BROKEN, MODULE_REPAIR,
                TERRAIN_PLAIN, TERRAIN_WATER, TERRAIN_MUD, SILHOUETTE_BOX)
from vehicles import TRACK_SIDES, RENDERERS, build_silhouette, ammo_stats, apply_to_ammo
from world import SHALLOWS, MID_WATER, MUD

_TERRAIN_OF = {SHALLOWS: TERRAIN_WATER, MID_WATER: TERRAIN_WATER, MUD: TERRAIN_MUD}

class TankPanelLink:
    def __init__(self, panel, player, modes, spectator):
        self.panel = panel
        self.player = player
        self.modes = modes
        self.spectator = spectator
        self._keys = [key_label(a) for a in AMMO_HOTKEYS]
        self._silhouettes = {}          # id(техники) -> Silhouette
        self._shown = None
        panel.on_select = player.select_ammo
        self.update()

    def _show(self, tank):
        """Сменилась техника на панели: ставим её силуэт (строится один раз)."""
        if tank is self._shown:
            return
        self._shown = tank
        silhouette = self._silhouettes.get(id(tank))
        if silhouette is None:
            renderer = RENDERERS[tank.kind]()
            silhouette = self._silhouettes[id(tank)] = build_silhouette(renderer, tank, SILHOUETTE_BOX)
        self.panel.set_silhouette(silhouette)

    @staticmethod
    def _penetration(tank, kind):
        if tank.kind is VehicleKind.SPG:        # у САУ пробитие берётся прямо из спецификации
            return tank.spec.penetration
        return apply_to_ammo(ammo_stats(tank.spec, kind), tank.mods).penetration

    def _modules(self, tank):
        tracks = tank.tracks
        views = []
        for side, rect in zip(TRACK_SIDES, tank.spec.layout.track_rects):
            if tracks.repair_side == side:
                total = tracks.repair_total
                progress = 1.0 - tracks.repair_left / total if total > 0.0 else 0.0
                views.append(ModuleView(rect, MODULE_REPAIR, progress))
            elif tracks.is_broken(side):
                views.append(ModuleView(rect, MODULE_BROKEN))
            else:
                views.append(ModuleView(rect, MODULE_OK))
        return views

    def update(self):
        """Каждый кадр после Match.update."""
        tank = self.spectator.target if self.spectator.active else self.player
        own = tank is self.player
        self._show(tank)

        slots = [AmmoSlot(kind, self._keys[i] if own else "", self._penetration(tank, kind))
                 for i, kind in enumerate(tank.spec.ammo_kinds)]
        panel = self.panel
        panel.set_ammo(slots, tank.ammo, own and self.modes.combat)
        panel.set_vitals(tank.hp, tank.max_hp, tank.reload_left, tank.reload_total, tank.speed_kmh)
        panel.set_modules(self._modules(tank))
        panel.set_stun(tank.stun_left)
        panel.set_lift(tank.lift_left, tank.lift_total)
        panel.set_terrain(_TERRAIN_OF.get(tank.terrain_kind, TERRAIN_PLAIN), tank.terrain_k)