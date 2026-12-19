"""game/hud/team_roster_link.py — связка плашки отряда с игрой."""
from engine import clamp, fmt_num
from ui import RosterEntry
from ..content import texts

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

def team_shape(tank, player):
    """Форма значка техники. У копии игрока arch_key = None, она тоже получает звезду."""
    if tank is player or tank.arch_key is None:
        return SHAPE_STAR
    return SHAPE_OF.get(tank.arch_key, "diamond")

class TeamRosterLink:

    def __init__(self, roster, fleet, spectator=None, vision=None):
        self.roster = roster
        self.player = fleet.player
        self.spectator = spectator
        self.vision = vision
        bots = [b.tank for b in fleet.bots]
        team = self.player.team
        # порядок в fleet.bots: копия, затем пары «союзник, враг», поэтому слоты двух команд симметричны
        self._allies = [self.player] + [t for t in bots if t.team is team]
        self._foes = [t for t in bots if t.team is not team]
        self._watched = None
        self.update()

    def _hp(self, tank):
        return tank.hp if self.vision is None else self.vision.known_hp(tank)

    def _hidden(self, tank):
        return self.vision is not None and tank.alive and not self.vision.vehicle_visible(tank)

    def _entry(self, tank, show_reload):
        shape = team_shape(tank, self.player)
        title = tank.title or tank.PLAYER_TITLE
        if not tank.alive:
            return RosterEntry(shape, False, 0.0, None, False, False, title,
                               ((texts.ROSTER_STATE, texts.ROSTER_DEAD),))
        hp = clamp(self._hp(tank) / tank.max_hp, 0.0, 1.0) if tank.max_hp > 0 else 0.0
        hp_text = "?" if self._hidden(tank) else f"{fmt_num(tank.hp)} / {fmt_num(tank.max_hp)}"
        rows = [(texts.ROSTER_HP, hp_text)]
        reload = None
        if show_reload:
            total = tank.reload_total
            if tank.reload_left <= 0.0 or total <= 0.0:
                reload, text = 1.0, texts.ROSTER_READY
            else:
                reload, text = clamp(1.0 - tank.reload_left / total, 0.0, 1.0), f"{tank.reload_left:.1f} с"
            rows.append((texts.ROSTER_RELOAD, text))
        return RosterEntry(shape, True, hp, reload, tank is self.player, tank is self._watched,
                           title, tuple(rows))

    def update(self):
        """Каждый кадр после Match.update."""
        sp = self.spectator
        self._watched = sp.target if sp is not None else None
        self.roster.set_entries([self._entry(t, True) for t in self._allies],      # своим: HP и перезарядка
                                [self._entry(t, False) for t in self._foes])       # врагам: только HP
        # суммарное здоровье живых машин каждой команды
        ally_hp = sum(t.hp for t in self._allies if t.alive)
        foe_hp = sum(self._hp(t) for t in self._foes if t.alive)
        scale = max(sum(t.max_hp for t in self._allies),
                    sum(t.max_hp for t in self._foes), 1.0)
        self.roster.set_hp_totals(ally_hp, foe_hp, scale)