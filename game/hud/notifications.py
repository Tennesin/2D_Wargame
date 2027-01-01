"""game/hud/notifications.py — сообщения о попаданиях: лента сверху и всплывающие числа над целью."""
import pygame

from engine import get_text, FONT_SIZE_HEADER, TargetType
from ui import (DamageFeed, FeedIcon, FeedTone, make_glyph, make_cross_overlay, make_upgrade_icon)
from ui.feed_icons import make_feed_icon
from ..match.loot.upgrades import UPGRADES, MAX_LEVEL

FEED_MAX = 5                 # сколько строк в ленте одновременно
FEED_LIFE = 3.5              # сколько секунд живёт строка
FEED_FADE = 0.8              # последние секунды строка плавно гаснет
FEED_TOP = 14                # отступ ленты от верхнего края окна, px
FEED_LINE_H = 26
FEED_SIZE = FONT_SIZE_HEADER

FLOAT_MAX = 24               # сколько всплывающих чисел одновременно
FLOAT_LIFE = 1.1
FLOAT_START_PX = 80.0        # на сколько выше центра цели число появляется (px мира)
FLOAT_RISE_PX = 140.0        # на сколько оно поднимается за время жизни (px мира)
FLOAT_SIZE = 22

C_GOOD = (110, 220, 110)
C_BAD = (240, 80, 70)
C_WARN = (240, 200, 70)
C_DIM = (170, 176, 186)
C_SHADOW = (0, 0, 0)

ICON_PX = 26
PIP_ON, PIP_OFF = (240, 210, 70), (30, 33, 38)

def _overlay(base, top):
    out = base.copy()
    out.blit(top, top.get_rect(center=out.get_rect().center))
    return out

def _track_fixed():
    a = make_glyph("track", ICON_PX)
    b = pygame.transform.smoothscale(make_feed_icon(FeedIcon.PLUS, FeedTone.GOOD), (ICON_PX, ICON_PX))
    out = pygame.Surface((a.get_width() + b.get_width() - 4, ICON_PX), pygame.SRCALPHA)
    out.blit(a, (0, 0))
    out.blit(b, (a.get_width() - 4, 0))
    return out

_ICON_BUILDERS = {
    "wall": lambda: make_glyph("wall", ICON_PX),
    "wall_broken": lambda: _overlay(make_glyph("wall", ICON_PX), make_cross_overlay(ICON_PX)),
    "track_broken": lambda: _overlay(make_glyph("track", ICON_PX), make_cross_overlay(ICON_PX)),
    "track_fixed": _track_fixed,
    "absorb_screen": lambda: make_upgrade_icon("armor", (ICON_PX, ICON_PX)),
    "absorb_track": lambda: make_glyph("track", ICON_PX),
}

def _faded(surf, alpha):
    """Копия поверхности с прозрачностью alpha (0..255). Исходную менять нельзя: она общая (кэш текста)."""
    if alpha >= 255:
        return surf
    out = surf.copy()
    out.set_alpha(alpha)
    return out

class _Line:
    __slots__ = ("text", "color", "age")

    def __init__(self, text, color):
        self.text, self.color, self.age = text, color, 0.0

class _Floater:
    __slots__ = ("x", "y", "text", "color", "age", "icon")

    def __init__(self, x, y, text, color, icon=None):
        self.x, self.y, self.text, self.color, self.icon = x, y, text, color, icon
        self.age = 0.0

class Notifier:
    """Принимает события боя (попадание, рикошет, промах) и показывает только те, что касаются игрока."""

    def __init__(self, player):
        self.player = player
        self.visible = None
        self.known = None
        self._feed = []
        self._floaters = []
        self.feed = DamageFeed()
        self._pending = []
        self.feed_top = FEED_TOP
        self._icons = {}

    # ---------- вывод ----------
    def say(self, text, color=C_DIM):
        """Строка в ленту."""
        self._feed.append(_Line(text, color))
        del self._feed[:-FEED_MAX]

    def float_at(self, x, y, text, color, icon=None):
        """Всплывающий значок и/или текст над точкой мира."""
        self._floaters.append(_Floater(x, y, text, color, icon))
        del self._floaters[:-FLOAT_MAX]

    def _icon(self, name):
        icon = self._icons.get(name)
        if icon is None:
            icon = self._icons[name] = _ICON_BUILDERS[name]()
        return icon

    def _upgrade_icon(self, key, level):
        cache_key = ("upgrade", key, level)
        icon = self._icons.get(cache_key)
        if icon is None:
            base = make_upgrade_icon(UPGRADES[key].icon, (34, 34), level)
            icon = pygame.Surface((34, 44), pygame.SRCALPHA)
            icon.blit(base, (0, 0))
            total = MAX_LEVEL * 7 + (MAX_LEVEL - 1) * 3
            x = 17 - total // 2
            for i in range(MAX_LEVEL):
                pygame.draw.rect(icon, PIP_ON if i < level else PIP_OFF, (x + i * 10, 37, 7, 7), border_radius=2)
            self._icons[cache_key] = icon
        return icon

    def _is_foe(self, vehicle):
        """Враг ли vehicle для игрока."""
        return vehicle is not self.player and vehicle.team is not self.player.team

    def _hidden(self, target):
        """Враг в тумане: игрок не должен знать, что с ним происходит."""
        return (self.known is not None and target.target_type is TargetType.VEHICLE
                and self._is_foe(target) and not self.known(target))

    def _push(self, icon, tone, value):
        """Событие для иконочной ленты. Одинаковые «иконка + тон» за один кадр складываются в одно число."""
        for item in self._pending:
            if item[0] is icon and item[1] is tone:
                item[2] += value
                return
        self._pending.append([icon, tone, value])

    # ---------- события боя ----------
    def on_hit(self, owner, target, normal, res, dealt):
        """Снаряд owner попал в target."""
        if self._hidden(target):
            return

        if res.ricochet:
            self.on_ricochet(owner, target)
            return
        me = self.player
        frag = dealt > 0.0 and res.damage_frac <= 0.0
        if target is me:
            self._hit_on_player(normal, res, dealt, frag)
        elif owner is me and target.target_type is TargetType.VEHICLE and self._is_foe(target):
            self._hit_on_enemy(target, normal, res, dealt, frag)
        elif owner is me and target.target_type is TargetType.WALL:
            self._hit_on_wall(target, dealt)

    def on_ricochet(self, owner, target):
        """Рикошеты в иконочную ленту не попадают."""
        if self._hidden(target):
            return

        me = self.player
        if target is me:
            self.float_at(me.x, me.y, "рикошет", C_GOOD)
        elif owner is me and target.target_type is TargetType.VEHICLE and self._is_foe(target):
            self.float_at(target.x, target.y, "рикошет", C_WARN)
        elif owner is me and target.target_type is TargetType.WALL:
            self.float_at(target.x, target.y, "рикошет", C_DIM)

    def on_miss(self, owner):
        """Промахи игнорируются."""

    def on_ram(self, a, b, dmg_a, dmg_b, zone_a, zone_b):
        """Танки a и b столкнулись."""
        me = self.player
        if me is a:
            foe, mine, theirs = b, dmg_a, dmg_b
        elif me is b:
            foe, mine, theirs = a, dmg_b, dmg_a
        else:
            return
        if foe.team is me.team:
            theirs = 0.0
        if mine <= 0.0 and theirs <= 0.0:
            return
        if theirs > 0.0:
            self._push(FeedIcon.RAM, FeedTone.GOOD, theirs)
            self.float_at(foe.x, foe.y, f"-{theirs:.0f}", C_GOOD)
        if mine > 0.0:
            self._push(FeedIcon.RAM, FeedTone.BAD, mine)
            self.float_at(me.x, me.y, f"-{mine:.0f}", C_BAD)

    def on_rock_ram(self, dmg):
        """Игрок получил урон от тарана камня."""
        if dmg > 0.0:
            self._push(FeedIcon.RAM, FeedTone.BAD, dmg)
            self.float_at(self.player.x, self.player.y, f"-{dmg:.0f}", C_BAD)

    def on_ram_static(self, tank, dmg_tank, dmg_other, name):
        """Танк врезался в стену: показываем только то, что касается игрока."""
        if tank is not self.player:
            return
        if dmg_tank > 0.0:
            self._push(FeedIcon.RAM, FeedTone.BAD, dmg_tank)
            self.float_at(tank.x, tank.y, f"-{dmg_tank:.0f}", C_BAD)

    def on_splash(self, owner, target, dealt):
        """Осколки фугаса задели target (не прямая цель)."""
        if self._hidden(target):
            return

        me = self.player
        if target is me:
            self._push(FeedIcon.SHIELD, FeedTone.WARN, dealt)
            self.float_at(me.x, me.y, f"-{dealt:.0f}", C_WARN)
        elif owner is me and target.target_type is TargetType.VEHICLE and self._is_foe(target):
            self._push(FeedIcon.SHELL, FeedTone.WARN, dealt)
            self.float_at(target.x, target.y, f"-{dealt:.0f}", C_WARN)
        elif owner is me and target.target_type is TargetType.WALL:
            if target.hp <= 0.0:
                self._wall_broken(target)

    def on_artillery(self, owner, target, dealt, stunned):
        """Взрыв САУ задел target."""
        me = self.player
        if target is not me:
            return
        self._push(FeedIcon.SHIELD, FeedTone.BAD, dealt)
        self.float_at(me.x, me.y, f"-{dealt:.0f}", C_BAD)
        if stunned:
            self.on_stun(owner, target)

    def on_track_broken(self, owner, target, side):
        """Сбитые гусеницы игнорируются."""
        if self._hidden(target):
            return

        me = self.player
        icon = self._icon("track_broken")
        if target is me:
            self.float_at(me.x, me.y, "", C_BAD, icon)
        elif owner is me and self._is_foe(target):
            self.float_at(target.x, target.y, "", C_GOOD, icon)

    def on_track_repaired(self, vehicle, side):
        if vehicle is self.player:
            self.float_at(vehicle.x, vehicle.y, "", C_GOOD, self._icon("track_fixed"))

    def on_wreck_heal(self, player, healed):
        """Игрок подобрал обломки и восстановил здоровье."""
        if healed <= 0.0:
            return
        self._push(FeedIcon.PLUS, FeedTone.GOOD, healed)
        self.float_at(player.x, player.y, f"+{healed:.0f}", C_GOOD)

    def on_wreck_tracks(self, player, count):
        """Игрок при полном здоровье потратил обломки на гусеницы."""
        if count <= 0:
            return
        self.float_at(player.x, player.y, "", C_GOOD, self._icon("track_fixed"))

    def on_upgrade_drop(self, title):
        """С последнего бота раунда выпали останки улучшения."""
        return

    def on_upgrade(self, player, key, level):
        """Игрок взял улучшение: значок с точками уровня над танком."""
        self.float_at(player.x, player.y, "", C_GOOD, self._upgrade_icon(key, level))

    def on_stun(self, owner, target):
        """Цель оглушена прямым попаданием HESH. Показываем только связанное с игроком."""
        return

    def on_module_absorb(self, owner, target, module, lost_mm):
        """Внешний модуль (гусеница, экран) съел часть пробития."""
        if self._hidden(target):
            return

        me = self.player
        if target is me:
            color = C_GOOD
        elif owner is me and target.target_type is TargetType.VEHICLE and self._is_foe(target):
            color = C_WARN
        else:
            return
        icon = self._icon("absorb_screen" if module == "screen" else "absorb_track")
        self.float_at(target.x, target.y + 90.0, f"-{lost_mm:.0f}", color, icon)

    # ---------- разбор попаданий ----------
    def _hit_on_player(self, normal, res, dealt, frag=False):
        me = self.player
        if frag:
            self._push(FeedIcon.SHIELD, FeedTone.WARN, dealt)
            self.float_at(me.x, me.y, f"-{dealt:.0f}", C_WARN)
        elif res.damage_frac <= 0.0:
            self._push(FeedIcon.SHIELD, FeedTone.GOOD, 0.0)
            self.float_at(me.x, me.y, "0", C_GOOD)
        elif res.damage_frac >= 1.0:
            self._push(FeedIcon.SHIELD, FeedTone.BAD, dealt)
            self.float_at(me.x, me.y, f"-{dealt:.0f}", C_BAD)
        else:
            self._push(FeedIcon.SHIELD, FeedTone.WARN, dealt)
            self.float_at(me.x, me.y, f"-{dealt:.0f}", C_WARN)

    def _hit_on_enemy(self, target, normal, res, dealt, frag=False):
        if frag:
            self._push(FeedIcon.SHELL, FeedTone.WARN, dealt)
            self.float_at(target.x, target.y, f"-{dealt:.0f}", C_WARN)
        elif res.damage_frac <= 0.0:
            self._push(FeedIcon.SHELL, FeedTone.BAD, 0.0)
            self.float_at(target.x, target.y, "0", C_DIM)
        elif res.damage_frac >= 1.0:
            self._push(FeedIcon.SHELL, FeedTone.GOOD, dealt)
            self.float_at(target.x, target.y, f"-{dealt:.0f}", C_GOOD)
        else:
            self._push(FeedIcon.SHELL, FeedTone.WARN, dealt)
            self.float_at(target.x, target.y, f"-{dealt:.0f}", C_WARN)

    def _hit_on_wall(self, wall, dealt):
        if wall.hp <= 0.0:
            self._wall_broken(wall)
        elif dealt <= 0.0:
            self.float_at(wall.x, wall.y, "0", C_DIM, self._icon("wall"))
        else:
            self.float_at(wall.x, wall.y, f"-{dealt:.0f}", C_WARN, self._icon("wall"))

    def _wall_broken(self, wall):
        self.float_at(wall.x, wall.y, "", C_DIM, self._icon("wall_broken"))

    def on_lift(self, vehicle):
        """Машину игрока подбросило тараном: стрелять нельзя, пока она не приземлится."""
        return

    # ---------- кадр ----------
    def update(self, dt):
        for group in (self._feed, self._floaters):
            for item in group:
                item.age += dt
        self._feed = [l for l in self._feed if l.age < FEED_LIFE]
        self._floaters = [f for f in self._floaters if f.age < FLOAT_LIFE]

        for icon, tone, value in self._pending:
            self.feed.push(icon, tone, value)
        self._pending.clear()
        self.feed.update(dt)

    def draw(self, screen, camera):
        self._draw_floaters(screen, camera)
        self._draw_feed(screen)
        self.feed.draw(screen)

    def _draw_floaters(self, screen, camera):
        for f in self._floaters:
            if self.visible is not None and not self.visible(f.x, f.y):
                continue
            u = f.age / FLOAT_LIFE
            sx, sy = camera.world_to_screen(f.x, f.y - FLOAT_START_PX - FLOAT_RISE_PX * u)
            alpha = 255 if u < 0.6 else int(255 * (1.0 - (u - 0.6) / 0.4))
            sx, sy = round(sx), round(sy)
            if f.icon is None:
                self._blit_text(screen, f.text, FLOAT_SIZE, f.color, (sx, sy), alpha)
                continue
            if alpha <= 0:
                continue
            icon = _faded(f.icon, alpha)
            if not f.text:
                screen.blit(icon, icon.get_rect(center=(sx, sy)))
                continue
            label = _faded(get_text(f.text, FLOAT_SIZE, f.color), alpha)
            shadow = _faded(get_text(f.text, FLOAT_SIZE, C_SHADOW), alpha)
            x = sx - (icon.get_width() + 4 + label.get_width()) // 2
            screen.blit(icon, icon.get_rect(midleft=(x, sy)))
            tx = x + icon.get_width() + 4
            screen.blit(shadow, shadow.get_rect(midleft=(tx + 1, sy + 1)))
            screen.blit(label, label.get_rect(midleft=(tx, sy)))

    def _draw_feed(self, screen):
        cx = screen.get_width() // 2
        y = self.feed_top + FEED_LINE_H // 2
        for line in self._feed:
            left = FEED_LIFE - line.age
            alpha = 255 if left >= FEED_FADE else int(255 * left / FEED_FADE)
            self._blit_text(screen, line.text, FEED_SIZE, line.color, (cx, y), alpha)
            y += FEED_LINE_H

    @staticmethod
    def _blit_text(screen, text, size, color, center, alpha):
        if alpha <= 0:
            return
        shadow = _faded(get_text(text, size, C_SHADOW), alpha)
        label = _faded(get_text(text, size, color), alpha)
        screen.blit(shadow, shadow.get_rect(center=(center[0] + 1, center[1] + 1)))
        screen.blit(label, label.get_rect(center=center))