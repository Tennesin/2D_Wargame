"""game/content/guide/page_enemies.py — страница инструкции «Враги»: типы техники ботов."""
from ai import ARCHETYPES, MIRROR_COLOR
from ai.artillery_brain import SCATTER_K
from engine import VehicleKind
from ui import SectionHeader, InfoText, AccordionRow, make_swatch_icon
from vehicles import NOSE_FLAT, NOSE_RU, SPG_PARAMS
from vehicles.spg.params import (SPG_RANGE_M, SPG_DEAD_K, SPG_RELOAD_S, SPG_HP_MIN, SPG_HP_MAX,
                                 SPG_INNER_K, SPG_EDGE_K, SPG_WALL_K, SPG_ARMOR_REF_MM, SPG_STUN_REF_S)
from ...hud.artillery_warning import RED
from ...match.rounds.schedule import UNLOCKS
from .. import texts
from .common import ROLE_RU
from .page_vehicles import vehicle_icon, VEHICLE_ICON_SIZE

ENEMY_TEXTS = {
    "universal": "Сбалансированный боец. Встречается с первого раунда.",
    "scout": "Лёгкий и быстрый, с малым калибром. Обходит строй по краю и заходит в борт и корму.",
    "bunker": "Тяжёлый и медлительный, с очень прочным лбом. Идёт первым и держится лбом к вам.",
    "destroyer": "Мощное орудие и слабая броня по бортам. Держит дистанцию и прячется за укрытиями.",
    "assault": "ПТ-САУ с толстым лбом и острым носом. Лезет в ближний бой.",
    "sniper": "ПТ-САУ с крупным калибром. Стреляет издалека, прячась за укрытиями.",
}

UNLOCK_ROUND = {key: n for n, key in UNLOCKS}

def _details(key, arch):
    """Подробности архетипа из его же полей (чтобы текст не расходился с балансом)."""
    rows = [f"Роль в строю: {ROLE_RU[arch.role]} (подробнее на странице «ИИ ботов»).",
            f"Базовая дистанция боя: около {arch.engage_dist_m:.0f} м. "
            "Преимущество в скорости или перезарядке сдвигает её."]
    if arch.kind is VehicleKind.TD:
        rows.append("ПТ-САУ: орудие без башни, поэтому ему приходится доворачивать корпус на цель.")
    if arch.retreat_hp > 0.0:
        rows.append(f"Охотнее ищет укрытие, когда здоровье ниже {arch.retreat_hp * 100:.0f}%.")
    if arch.cover_bias >= 0.5:
        rows.append("Часто прячется за камнями и стенами и выходит, когда в его сторону не смотрят.")
    if arch.standoff:
        rows.append("Дальнобойный: держит дистанцию и ищет огневую позицию с чистой линией огня.")
    if arch.flank_bias >= 0.5:
        rows.append("Охотно обходит противника, если лоб не пробивается.")
    if arch.aspect_drive > 0.0 and arch.aspect_deg >= 120.0:
        rows.append("Стремится зайти противнику в борт и корму.")
    elif arch.aspect_drive > 0.0 and arch.aspect_deg <= 10.0:
        rows.append("Старается держаться к противнику лбом.")
    caps = arch.caps
    rows.append(f"Потолок сборки: калибр до {caps['gun_caliber_mm']} мм, лоб до {caps['front_armor_mm']} мм, "
                f"борт до {caps['side_armor_mm']} мм, корма до {caps['rear_armor_mm']} мм.")
    if arch.nose != NOSE_FLAT:
        rows.append(f"Нос корпуса: {NOSE_RU[arch.nose]}.")
    if arch.screen_mm[1] > 0.0:
        rows.append(f"Лобовые экраны {arch.screen_mm[0]:.0f}–{arch.screen_mm[1]:.0f} мм.")
    if key in UNLOCK_ROUND:
        rows.append(f"Выживание: открывается с раунда {UNLOCK_ROUND[key]}, если включены все типы "
                    "(при отключённых ранних типах открытие приходит раньше). "
                    "Против сильно «выкрученной» техники игрока может появиться ещё раньше.")
    rows.append("Командный бой: открытий по раундам нет, тип доступен сразу, если отмечен в «Новой игре».")
    return rows

def _sau_details():
    cal = SPG_PARAMS["gun_caliber_mm"]
    return [
        f"Калибр {cal.min:.0f}–{cal.max:.0f} мм. От него зависят дальность ({SPG_RANGE_M[0]:.0f}–{SPG_RANGE_M[1]:.0f} м), "
        f"перезарядка ({SPG_RELOAD_S[0]:.0f}–{SPG_RELOAD_S[1]:.0f} с), радиус взрыва и урон.",
        f"Мёртвая зона: ближе {SPG_DEAD_K * 100:.0f}% своей дальности САУ не стреляет и пытается отъехать.",
        f"Здоровья мало: {SPG_HP_MIN}–{SPG_HP_MAX} HP, броня не больше {SPG_PARAMS['front_armor_mm'].max:.0f} мм.",
        "Орудие без башни: сектор наводки узкий, корпус САУ доворачивает сама.",
        f"Целится по упреждённой точке. Снаряд ложится с разбросом около {SCATTER_K * 100:.0f}% дистанции.",
        "Не стреляет, если взрыв заденет союзника (при включённом «Уроне по союзникам»).",
        "Выживание: бывает в группах из двух и более врагов. Если в «Новой игре» включена только артиллерия, "
        "приходят одни САУ, в том числе по одной.",
        "Командный бой: может входить в обе команды наравне с остальными типами.",
        "Ведёт себя как «тыловая» машина: держится за строем своих и отходит, если противник подошёл вплотную.",
    ]

def _circle_details():
    return [
        "Внешний круг — граница взрыва. Четыре треугольника сходятся к центру: когда они сойдутся, снаряд упадёт.",
        f"Внутренний круг (зона максимума) составляет {SPG_INNER_K * 100:.0f}% внешнего. "
        f"Там номинальный урон полный и цель оглушается (около {SPG_STUN_REF_S:g} с у эталонного калибра).",
        f"В кольце номинальный урон падает до {SPG_EDGE_K * 100:.0f}% на границе. "
        f"Броня ближайшей грани ослабляет урон в любой точке круга: чем она толще, тем слабее удар "
        f"(опорная броня {SPG_ARMOR_REF_MM:.0f} мм).",
        f"Стены получают урон ×{SPG_WALL_K:g}. Камни и стены от взрыва не защищают.",
        "Гусеницу взрыв сбивает только если центр круга пришёлся прямо на неё.",
        "Боты сами выезжают из круга, если успевают.",
    ]

def build():
    col = VEHICLE_ICON_SIZE[0]
    sw = 40
    items = [
        InfoText("Этими типами техники управляет ИИ. В выживании это враги, которые выходят группами и "
                 "становятся сильнее с каждым раундом. В командном бою те же типы входят в обе команды: "
                 "один и тот же тип появляется и у союзников, и у противников, с одинаковой сборкой. "
                 "Какие типы могут появиться, настраивается в «Новой игре»."),
        InfoText(texts.GUIDE_EXPAND_HINT),
        SectionHeader("Обычные типы"),
    ]
    for key, arch in ARCHETYPES.items():
        if arch.kind is VehicleKind.SPG:
            continue
        items.append(AccordionRow(make_swatch_icon(arch.color), arch.name,
                                  ENEMY_TEXTS.get(key, ""), _details(key, arch), col_w=sw))

    items += [
        SectionHeader("Копия вашего танка"),
        AccordionRow(make_swatch_icon(MIRROR_COLOR), "Копия",
                     "Командный бой: у противника в зеркальном слоте стоит точная копия вашей машины.", [
                         "Собрана по вашим значениям из Конструктора, с вашим дизайном деталей.",
                         "Управляется ИИ как «Линия». Значок на плашке отряда: звезда.",
                         "Позволяет честно сравнить вашу игру с игрой ИИ на одной и той же технике.",
                     ], col_w=sw),
        SectionHeader("Артиллерия"),
        AccordionRow(vehicle_icon(VehicleKind.SPG), "САУ",
                     "Хрупкая машина без башни. Стреляет фугасами по дуге издалека, поэтому стены и камни "
                     "от неё не защищают. Вплотную не стреляет и пытается отъехать.",
                     _sau_details(), col_w=col),
        AccordionRow(make_swatch_icon(RED), "Красный круг",
                     "После выстрела на земле появляется красный круг. Успейте выехать, пока треугольники "
                     "не сошлись к центру.", _circle_details(), col_w=sw),
    ]
    return items