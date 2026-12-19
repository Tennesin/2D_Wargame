"""game/hud/kill_feed_link.py — связка ленты гибели с игрой: замечает погибшую технику
и кладёт в ленту «убийца → жертва с крестом» (или только жертву, если убийцы нет)."""
from ui import make_team_icon, make_dead_icon, KILL_ICON_PX
from ui.team_roster import ALLY_COLOR, FOE_COLOR
from .team_roster_link import team_shape

class KillFeedLink:
    def __init__(self, feed, fleet):
        self.feed = feed
        self.fleet = fleet
        self.player = fleet.player
        self._seen = {}              # id машины -> машина (пока была жива)
        self._icons = {}
        self.update()

    def update(self):
        """Каждый кадр после Match.update."""
        current = {id(t): t for t in self.fleet.vehicles if t.alive}
        self._seen.update(current)
        for key, tank in list(self._seen.items()):
            if not tank.alive:
                del self._seen[key]
                self._announce(tank)
            elif key not in current:         # убрана без гибели (откат расстановки группы)
                del self._seen[key]

    def _icon(self, tank, dead):
        ally = tank.team is self.player.team
        key = (team_shape(tank, self.player), ally, dead)
        icon = self._icons.get(key)
        if icon is None:
            maker = make_dead_icon if dead else make_team_icon
            icon = self._icons[key] = maker(key[0], KILL_ICON_PX, ALLY_COLOR if ally else FOE_COLOR)
        return icon

    def _announce(self, victim):
        killer = victim.killer
        if killer is not None and (killer is victim or killer.team is victim.team):
            killer = None
        self.feed.push(self._icon(victim, True), None if killer is None else self._icon(killer, False))