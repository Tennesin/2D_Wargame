"""ai/roster/archetypes.py — архетипы: профиль сборки + доктрина поведения."""
from dataclasses import dataclass, field, replace

from engine import VehicleKind
from vehicles import TANK_PARAMS, NOSE_FLAT, NOSE_PIKE, SPG_PARAMS
from ..team.roles import Role

def _reference_weights():
    """Доли ползунков эталона, поделённые на максимальную (самая большая доля становится 1.0)."""
    frac = {k: (p.default - p.min) / (p.max - p.min) for k, p in TANK_PARAMS.items()}
    top = max(frac.values())
    return {k: v / top for k, v in frac.items()}

@dataclass(frozen=True)
class Archetype:
    name: str
    weights: dict                       # ключи как в TANK_PARAMS, значения 0..1
    color: tuple                        # цвет башни и маски
    engage_dist_m: float                # желаемая дистанция боя
    flank_bias: float                   # 0..1: охота обходить, если лоб не пробивается
    retreat_hp: float = 0.0
    jitter: float = 0.06                # разброс весов у каждого экземпляра
    cover_bias: float = 0.0             # склонность прятаться: 0 лезет напролом, 1 осторожный
    spawn_weight: float = 1.0           # относительная частота появления
    edge_k: float = 1.0                 # насколько характеристики сдвигают дистанцию боя
    aspect_deg: float = 90.0            # куда стремится: 0 лоб, 90 борт, 180 корма
    aspect_tol_deg: float = 30.0        # допуск: в этих пределах бот считается «на позиции»
    aspect_drive: float = 0.0           # постоянная тяга к позиции
    damage_band: tuple = (0.5, 0.5)     # где на ползунке урона (0..1 внутри коридора калибра) выбирается значение
    pen_band: tuple = (0.5, 0.5)        # то же для пробития
    emblem: str = ""                    # деталь на башне для узнавания: "" нет, "chevron" и т.д.
    kind: VehicleKind = VehicleKind.MBT # тип техники: ОБТ, ПТ-САУ или САУ
    nose: str = NOSE_FLAT               # нос корпуса
    screen_mm: tuple = (0.0, 0.0)       # (мин, макс) толщины лобовых экранов, мм; кратно шагу ползунка
    caps: dict = field(default_factory=dict)
    standoff: bool = False              # дальнобойный: держит дистанцию и ищет позицию с линией огня
    length_shift: tuple = (0.0, 0.0)
    ally_color: tuple = (200, 64, 56)  # цвет, если машина в команде игрока
    role: Role = Role.LINE
    vision_k: float = 1.0

@dataclass(frozen=True)
class Skill:
    reaction: tuple = (0.4, 0.9)      # задержка перед первым выстрелом по новой линии огня, с
    lead_k: float = 0.8               # качество упреждения: 1.0 идеально
    think_hz: float = 8.0             # как часто бот «думает»

DEFAULT_SKILL = Skill()

_w = _reference_weights()

UNIVERSAL = Archetype(
    "Универсал", _w, (64, 140, 200), ally_color=(200, 64, 56),
    engage_dist_m=22.0, flank_bias=0.3,
    jitter=0.0, retreat_hp=0.35, cover_bias=0.3,
    aspect_deg=150.0, aspect_tol_deg=30.0, aspect_drive=1.6,
    damage_band=(0.00, 0.25), pen_band=(0.40, 0.60),
    caps={"gun_caliber_mm": 165, "front_armor_mm": 550, "side_armor_mm": 200,
          "rear_armor_mm": 75, "engine_power_hp": 2400}
)

BUNKER = Archetype(
    "Бункер",
    {"gun_caliber_mm": 0.45, "front_armor_mm": 1.0, "side_armor_mm": 0.9,
     "rear_armor_mm": 0.7, "engine_power_hp": 0.8},
    (36, 66, 150), ally_color=(150, 36, 44),
    engage_dist_m=16.0, flank_bias=0.0,
    retreat_hp=0.0, cover_bias=0.0,
    spawn_weight=0.5, edge_k=0.3,
    aspect_deg=0.0, aspect_tol_deg=35.0, aspect_drive=3.0,
    damage_band=(0.80, 1.00), pen_band=(0.80, 1.00), emblem="chevron",
    caps={"gun_caliber_mm": 130, "front_armor_mm": 700, "side_armor_mm": 375,
          "rear_armor_mm": 200, "engine_power_hp": 1800},
    length_shift=(-6.0, -2.0), role=Role.ANCHOR, vision_k=0.8,
)

DESTROYER = Archetype(
    "Уничтожитель",
    {"gun_caliber_mm": 1.0, "front_armor_mm": 0.65, "side_armor_mm": 0.10,
     "rear_armor_mm": 0.08, "engine_power_hp": 0.5},
    (96, 72, 214), ally_color=(196, 48, 104),
    engage_dist_m=100.0, flank_bias=0.2,
    retreat_hp=0.5, cover_bias=0.8,
    spawn_weight=0.8, edge_k=0.3,
    aspect_deg=120.0, aspect_tol_deg=60.0, aspect_drive=0.8,
    damage_band=(0.80, 1.00), pen_band=(0.80, 1.00), emblem="chevron",
    caps={"gun_caliber_mm": 205, "front_armor_mm": 350, "side_armor_mm": 80,
          "rear_armor_mm": 60, "engine_power_hp": 1500},
    standoff=True, length_shift=(4.0, 10.0), role=Role.SUPPORT, vision_k=1.15,
)

SCOUT = Archetype(
    "Разведчик",
    {"gun_caliber_mm": 0.35, "front_armor_mm": 0.15, "side_armor_mm": 0.10,
     "rear_armor_mm": 0.08, "engine_power_hp": 1.0},
    (110, 175, 235), ally_color=(235, 120, 105),
    engage_dist_m=26.0, flank_bias=0.8,
    retreat_hp=0.3, cover_bias=0.2,
    spawn_weight=1.2, edge_k=1.0,
    aspect_deg=165.0, aspect_tol_deg=25.0, aspect_drive=2.5,
    damage_band=(0.00, 0.25), pen_band=(0.40, 0.60),
    caps={"gun_caliber_mm": 105, "front_armor_mm": 150, "side_armor_mm": 100,
          "rear_armor_mm": 60, "engine_power_hp": 3000},
    length_shift=(-4.0, 2.0), role=Role.FLANKER, vision_k=1.4,
)

ASSAULT = Archetype(
    "Штурм",
    {"gun_caliber_mm": 0.65, "front_armor_mm": 1.0, "side_armor_mm": 0.12,
     "rear_armor_mm": 0.08, "engine_power_hp": 0.75},
    (30, 120, 150), ally_color=(165, 55, 45),
    engage_dist_m=10.0, flank_bias=0.0,
    retreat_hp=0.0, cover_bias=0.0,
    spawn_weight=0.6, edge_k=0.0,
    aspect_deg=0.0, aspect_tol_deg=35.0, aspect_drive=2.5,
    damage_band=(0.55, 0.75), pen_band=(0.55, 0.75),
    kind=VehicleKind.TD, nose=NOSE_PIKE, screen_mm=(15.0, 45.0),
    caps = {"gun_caliber_mm": 155, "front_armor_mm": 550, "side_armor_mm": 120,
        "rear_armor_mm": 75, "engine_power_hp": 2500},
    length_shift=(-10.0, -4.0), role=Role.ANCHOR, vision_k=0.8,
)

SNIPER = Archetype(
    "Дальнобой",
    {"gun_caliber_mm": 1.0, "front_armor_mm": 0.10, "side_armor_mm": 0.06,
     "rear_armor_mm": 0.05, "engine_power_hp": 0.5},
    (140, 120, 230), ally_color=(222, 96, 140),
    engage_dist_m=130.0, flank_bias=0.0,
    retreat_hp=0.5, cover_bias=0.6,
    spawn_weight=0.7, edge_k=0.2,
    aspect_deg=0.0, aspect_tol_deg=180.0, aspect_drive=0.0,
    damage_band=(0.85, 1.0), pen_band=(0.85, 1.0),
    kind=VehicleKind.TD,
    caps={"gun_caliber_mm": 215, "front_armor_mm": 100, "side_armor_mm": 80,
          "rear_armor_mm": 60, "engine_power_hp": 1800},
    standoff=True, length_shift=(8.0, 16.0), role=Role.SUPPORT, vision_k=1.5,
)

ARTILLERY = Archetype(
    "Артиллерия",
    {"gun_caliber_mm": 0.75, "front_armor_mm": 0.35, "side_armor_mm": 0.30,
     "rear_armor_mm": 0.30, "engine_power_hp": 0.50},
    (30, 195, 170), ally_color=(200, 120, 40),
    engage_dist_m=110.0, flank_bias=0.0,
    jitter=0.06, kind=VehicleKind.SPG,
    caps={key: p.max for key, p in SPG_PARAMS.items()},
    role=Role.ARTILLERY, vision_k=0.9,
)

ARCHETYPES = {"universal": UNIVERSAL, "bunker": BUNKER,
              "destroyer": DESTROYER, "scout": SCOUT,
              "assault": ASSAULT, "sniper": SNIPER,
              "artillery": ARTILLERY}

MIRROR_COLOR = (90, 110, 230)    # цвет вражеской копии танка игрока

def mirror_archetype(kind, color):
    """Доктрина для копии танка игрока."""
    return replace(UNIVERSAL, name="Копия", color=color, kind=kind)