"""game/hud/debug.py — строки отладки (Tab)."""
import pygame
from collections import Counter
import math
import time

from engine import PX_PER_M, VehicleKind
from inputs import Action, key_label
from world import CHUNK_SIZE
from world.vision import blockers_near, can_see, view_polygon
from ui.damage_feed import occupied_corner
from ui.upgrade_bar import right_zone

class DebugOverlay:
    """Строки отладки (Tab)."""
    TOP = 12
    LINE_H = 20
    REFRESH_MS = 200
    MARGIN = 10
    COL_GAP = 16
    BOTTOM_GAP = 8

    def __init__(self, *, clock, ctx, camera_ctrl, tank, world, seed, input_handler,
                 modes, loot=None, ram=None, show_fps=False, spawner=None):
        self.clock = clock
        self.camera = ctx.camera
        self.camera_ctrl = camera_ctrl
        self.tank = tank
        self.world = world
        self.seed = seed
        self.input = input_handler
        self.modes = modes
        self.walls = ctx.walls
        self.terrain = ctx.terrain
        self._vision_text = "-"
        self.fleet = ctx.fleet
        self.effects = ctx.effects
        self.loot = loot
        self.ram = ram
        self.spawner = spawner
        self.visible = False
        self.show_fps = show_fps
        self._font = pygame.font.Font(None, 22)
        self._k = {a: key_label(a) for a in Action}
        self._left = []             # технические строки (левый край)
        self._right = []            # игровые строки (правый край)
        self._next_refresh = 0      # момент (мс), когда пора пересобрать строки
        self._mode = None           # "full" / "fps" / None: что показывалось в прошлый раз
        self.map_rect = None

    def handle_hotkeys(self):
        if self.input.was_pressed(Action.TOGGLE_DEBUG):
            self.visible = not self.visible

    def _left_lines(self):
        """Технические строки: окно, камера, мир, ввод. Рисуются у левого края."""
        k = self._k
        t = self.tank
        owner = self.input.mouse_owner.name if self.input.mouse_owner else "-"
        return [
            f"FPS: {self.clock.get_fps():.0f}",
            f"Zoom: {self.camera.zoom:.2f} (1 m = {PX_PER_M * self.camera.zoom:.0f} px)",
            f"Free camera ({k[Action.TOGGLE_FREE_CAM]}): {'ON' if self.camera_ctrl.free_camera else 'OFF'}",
            f"X: {t.x:.0f}  Y: {t.y:.0f}",
            f"Pos (m): {t.x / PX_PER_M:.1f}, {t.y / PX_PER_M:.1f}",
            f"Chunk: {int(t.x // CHUNK_SIZE)}, {int(t.y // CHUNK_SIZE)}",
            f"Grass: {self.world.grass_at(t.x, t.y):.2f}",
            f"Seed: {self.seed}",
            f"Walls: {len(self.walls.items)}",
            f"Mouse owner: {owner}",
            f"Turret follow ({k[Action.LOCK_TURRET]}): {'ON' if self.modes.turret_follow else 'OFF'}",
            f"Combat ({k[Action.COMBAT]}): {'ON' if self.modes.combat else 'OFF'}",
        ]

    def _right_lines(self):
        """Игровые строки: своя техника, боты, раунды, таран. Рисуются у правого края."""
        t = self.tank
        s = t.spec
        return [
            f"Hull: {t.hull_angle:.0f}  Turret: {t.turret_angle:.0f}",
            f"Speed: {t.speed_kmh:.1f} km/h",
            f"Reload: {t.reload_left:.1f}s",
            f"Vision: {t.vision_px / PX_PER_M:.0f} m  {self._vision_text}",
            f"Hull class: {s.HULL_CLASS.name if hasattr(s, 'HULL_CLASS') else '-'}  "
            f"layout: {s.layout.key}  nose: {getattr(s, 'nose', '-')}  "
            f"index: {getattr(s, 'hull_index', 0.0):+.2f}",
            f"Hull scale: {s.HULL_SCALE:.2f}  size_k: {s.size_k:.3f}",
            f"Hitbox: {2 * s.COLLISION_HALF_W_PX / PX_PER_M:.2f} x {2 * s.COLLISION_HALF_L_PX / PX_PER_M:.2f} m",
            f"Push: {math.hypot(t.push_vx, t.push_vy) / PX_PER_M:.1f} m/s  hull_rate: {t.hull_rate:.0f} deg/s  "
            f"inertia: {s.inertia:.0f} t*m2",
            f"Terrain speed k: {t.terrain_k:.2f}  kind: {t.terrain_kind.name if t.terrain_kind else '-'}",
            f"Tracks HP: L {t.tracks.health['left'] * 100:.0f}%  R {t.tracks.health['right'] * 100:.0f}%  "
            f"({s.track_mm:.0f} мм, шкала {s.track_max_hp:.0f})",
            f"Mods: dmg x{t.mods.dmg_k:.2f} pen x{t.mods.pen_k:.2f} spd x{t.mods.shell_speed_k:.2f} "
            f"rng x{t.mods.shell_range_k:.2f} arm x{t.mods.armor_k:.2f} pwr x{t.mods.power_k:.2f} "
            f"turn x{t.mods.turn_k:.2f} blast x{t.mods.blast_taken_k:.2f}",
            f"Upgrades: {self._upgrades()}",
            f"Bot hulls: {self._bot_hulls()}",
            f"AI: {self._intents()}",
            f"Arty: {self._arty_status()}  shells in flight {len(self.effects.artillery_shells)}",
        ] + self._round_lines() + self._ram_lines()

    def draw(self, screen):

        if self.visible:
            mode = "full"
            self._draw_contact(screen)
            self._draw_vision(screen)
        elif self.show_fps:
            mode = "fps"
        else:
            self._mode = None
            return

        now = pygame.time.get_ticks()
        if mode != self._mode or now >= self._next_refresh:
            if mode == "full":
                left, right = self._left_lines(), self._right_lines()
            else:
                left, right = [f"FPS: {self.clock.get_fps():.0f}"], []
            self._left = self._render(left)
            self._right = self._render(right)
            self._mode = mode
            self._next_refresh = now + self.REFRESH_MS

        w, h = screen.get_size()
        left_limit = occupied_corner(h)[1] - self.BOTTOM_GAP       # выше панели танка
        self._draw_columns(screen, self._left, self.MARGIN, False, left_limit)
        self._draw_right(screen, w, h)

    def _draw_right(self, screen, w, h):
        """Игровые строки прижаты к низу: в выживании над слотами, иначе у края экрана."""
        if self.spawner is not None:
            bottom = right_zone((w, h)).top - self.BOTTOM_GAP
        else:
            bottom = h - self.MARGIN
        top = self.TOP if self.map_rect is None else self.map_rect.bottom + self.BOTTOM_GAP
        per_col = max(1, (bottom - top) // self.LINE_H)
        edge = w - self.MARGIN
        for start in range(0, len(self._right), per_col):
            chunk = self._right[start:start + per_col]
            y = bottom - len(chunk) * self.LINE_H
            for shadow, label in chunk:
                rect = label.get_rect(topright=(edge, y))
                screen.blit(shadow, rect.move(1, 1))
                screen.blit(label, rect)
                y += self.LINE_H
            edge -= max(label.get_width() for _, label in chunk) + self.COL_GAP

    def _render(self, lines):
        """Строки -> готовые поверхности (тень, текст)."""
        return [(self._font.render(text, True, (0, 0, 0)),
                 self._font.render(text, True, (255, 255, 255)))
                for text in lines]

    def _draw_columns(self, screen, rendered, edge, from_right, limit):
        """Рисует строки столбцами от края edge. Столбец не опускается ниже limit:
        лишние строки переходят в новый столбец (от правого края влево, от левого вправо)."""
        if not rendered:
            return
        per_col = max(1, (limit - self.TOP) // self.LINE_H)
        for start in range(0, len(rendered), per_col):
            chunk = rendered[start:start + per_col]
            width = max(label.get_width() for _, label in chunk)
            y = self.TOP
            for shadow, label in chunk:
                if from_right:
                    rect = label.get_rect(topright=(edge, y))
                else:
                    rect = label.get_rect(topleft=(edge, y))
                screen.blit(shadow, rect.move(1, 1))
                screen.blit(label, rect)
                y += self.LINE_H
            edge += -(width + self.COL_GAP) if from_right else (width + self.COL_GAP)

    def _mult_lines(self):
        """Множители шансов архетипов, разбитые на две строки (вторая со сдвигом под первой)."""
        items = [f"{name} x{v:.1f}" for name, v in self.spawner.multipliers.items()]
        if not items:
            return ["Spawn mult: -"]
        half = (len(items) + 1) // 2
        lines = ["Spawn mult: " + "  ".join(items[:half])]
        if items[half:]:
            lines.append(" ".join(items[half:]))
        return lines

    def _round_lines(self):
        """Строки про раунды (выживание) или про состав команд (режимы без раундов)."""
        sp = self.spawner
        if sp is None:
            mine = len(self.fleet.team_vehicles(self.tank.team))
            foes = len(self.fleet.enemies_of(self.tank))
            return [f"Teams: свои {mine}  враги {foes}  ботов {len(self.fleet.bots)}"]
        lines = [
            f"Round {sp.round} {sp.phase.name}  left {sp.time_left:.0f}s  "
            f"bots {len(self.fleet.bots)}  spawned {sp.spawned}",
            f"Fit: {sp.fit_info}",
            "Threat: " + "  ".join(f"{name} {v:.2f}" for name, v in sp.profile.items()),
        ]
        return lines + self._mult_lines()

    def _ram_lines(self):
        """Последний удар танков: сближение, импульсы, изменения скорости и вращения, урон."""
        last = None if self.ram is None else self.ram.last
        if last is None:
            return ["Ram: -"]
        return [
            f"Ram {last['age']:.1f}s ago: {last['a']} x {last['b']}  closing {last['closing']:.1f} m/s  "
            f"e {last['e']:.2f}",
            f"   jn {last['jn']:.0f}  jt {last['jt']:.0f}  dv {last['dv_a']:.1f}/{last['dv_b']:.1f} m/s  "
            f"dw {last['dw_a']:.0f}/{last['dw_b']:.0f} deg/s",
            f"   dmg {last['dmg_a']:.0f}/{last['dmg_b']:.0f}  zones {last['zone_a']}/{last['zone_b']}",
        ]

    def _draw_contact(self, screen):
        """Точка и нормаль последнего удара на карте (показывается 1.5 с)."""
        last = None if self.ram is None else self.ram.last
        if last is None or last["age"] > 1.5:
            return
        sx, sy = self.camera.world_to_screen(last["x"], last["y"])
        pygame.draw.circle(screen, (255, 70, 60), (round(sx), round(sy)), 6, 2)
        pygame.draw.line(screen, (255, 220, 60), (sx, sy),
                         (sx + last["nx"] * 40, sy + last["ny"] * 40), 2)

    def _draw_vision(self, screen):
        """Круг обзора игрока, его реальный веер (камни и стены закрывают взгляд) и линии до врагов."""
        t = self.tank
        if not t.alive:
            self._vision_text = "-"
            return
        started = time.perf_counter()
        vx, vy = t.hull_obb()[:2]
        radius = t.vision_px
        blockers = blockers_near(self.walls, vx, vy, radius + 500.0)
        poly = view_polygon(blockers, vx, vy, radius)
        cam = self.camera
        pygame.draw.polygon(screen, (90, 220, 255), [cam.world_to_screen(x, y) for x, y in poly], 2)
        cx, cy = cam.world_to_screen(vx, vy)
        pygame.draw.circle(screen, (60, 120, 160), (round(cx), round(cy)),
                           max(1, round(radius * cam.zoom)), 1)

        seen = foes = 0
        for tank in self.fleet.vehicles:
            if tank is t or not tank.alive or tank.team is t.team:
                continue
            foes += 1
            ok = can_see(blockers, vx, vy, radius, tank)
            seen += ok
            tx, ty = cam.world_to_screen(*tank.hull_obb()[:2])
            pygame.draw.line(screen, (90, 230, 90) if ok else (230, 80, 70), (cx, cy), (tx, ty), 1)
        ms = (time.perf_counter() - started) * 1000.0
        self._vision_text = f"seen {seen}/{foes}  {ms:.1f} ms"

    def _arty_status(self):
        """Сколько САУ, сколько из них не стреляют из-за своих и сколько готовы к выстрелу."""
        total = hold = pending = 0
        for b in self.fleet.bots:
            brain = b.brain
            if not hasattr(brain, "pending_zone"):
                continue
            total += 1
            hold += brain.hold_reason == "ally"
            pending += brain.pending_zone is not None
        return f"{total}  hold(ally) {hold}  pending {pending}" if total else "-"

    def _upgrades(self):
        """Ячейки улучшений и сколько обломков и останков лежит на карте."""
        if self.loot is None:
            return "-"
        cells = " | ".join(f"{s[0]} {s[1]}" if s else "-" for s in self.loot.slots.slots)
        return f"{cells}   remains {len(self.loot.remains)}  wrecks {len(self.loot.wrecks)}"

    def _bot_hulls(self):
        """Сколько ботов каждого вида."""
        counts = Counter()
        for b in self.fleet.bots:
            kind = b.brain.arch.kind                       # есть у обоих мозгов
            name = b.tank.spec.HULL_CLASS.name if kind is VehicleKind.MBT else kind.name
            counts[name] += 1
        return "  ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "-"

    def _intents(self):
        """Сколько ботов чем заняты."""
        counts = Counter()
        for b in self.fleet.bots:
            name = b.brain.intent.name
            why = getattr(b.brain, "_retreat_why", "")
            if why:
                name += f"({why})"
            counts[name] += 1
        return "  ".join(f"{k} {v}" for k, v in sorted(counts.items())) or "-"