"""game/hud/team_roster_link.py — связка плашки отряда с игрой: состав команд запоминается при старте,
каждый кадр здоровье и перезарядка превращаются в простые данные для виджета."""
from engine import clamp
from ui import RosterEntry

SHAPE_OF = {
    "universal": "diamond_line",     # ромб с одной линией
    "scout": "diamond",              # обычный ромб
    "bunker": "diamond_lines3",      # ромб с тремя линиями
    "destroyer": "diamond_x",        # ромб с крестом
    "assault": "triangle_rays",      # треугольник с тремя лучами
    "sniper": "triangle",            # обычный треугольник
    "artillery": "square",           # квадрат
}
SHAPE_STAR = "star"                  # танк игрока и зеркальный танк бота

class TeamRosterLink:
    def __init__(self, roster, fleet):
        self.roster = roster
        self.player = fleet.player
        bots = [b.tank for b in fleet.bots]
        team = self.player.team
        # порядок в fleet.bots: копия, затем пары «союзник, враг», поэтому слоты двух команд симметричны
        self._allies = [self.player] + [t for t in bots if t.team is team]
        self._foes = [t for t in bots if t.team is not team]
        self.update()

    def _shape(self, tank):
        if tank is self.player or tank.arch_key is None:     # у копии игрока arch_key = None
            return SHAPE_STAR
        return SHAPE_OF.get(tank.arch_key, "diamond")

    def _entry(self, tank, show_reload):
        shape = self._shape(tank)
        if not tank.alive:
            return RosterEntry(shape, False, 0.0, None)
        hp = clamp(tank.hp / tank.max_hp, 0.0, 1.0) if tank.max_hp > 0 else 0.0
        reload = None
        if show_reload:
            total = tank.reload_total
            if tank.reload_left <= 0.0 or total <= 0.0:
                reload = 1.0
            else:
                reload = clamp(1.0 - tank.reload_left / total, 0.0, 1.0)
        return RosterEntry(shape, True, hp, reload)

    def update(self):
        """Каждый кадр после Match.update."""
        self.roster.set_entries([self._entry(t, True) for t in self._allies],      # своим: HP и перезарядка
                                [self._entry(t, False) for t in self._foes])       # врагам: только HP