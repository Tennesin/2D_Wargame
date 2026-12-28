"""Страница «Снаряды»."""
from engine import AmmoKind
from ui import IconRow
from ui.ammo_icons import make_ammo_icon
from vehicles import AMMO_TYPES
from vehicles.gun.params import HESH_MIN_CAL_MM

ICON_SIZE = (56, 32)

AMMO = (
    (AmmoKind.AP, "Бронебойный",
     "Быстрый и точный. Под острым углом рикошетит."),
    (AmmoKind.HEAT, "Кумулятивный",
     "Пробивает лучше, летит медленнее. Плохо проходит экраны и гусеницы."),
    (AmmoKind.HE, "Осколочно-фугасный",
     "Ранит осколками по площади, даже без пробития. Броню почти не пробивает."),
    (AmmoKind.HESH, "HESH",
     f"Замена кумулятивному от {HESH_MIN_CAL_MM} мм. Большой урон, осколки и оглушение, "
     "но слабое пробитие."),
)

def build():
    return [IconRow(make_ammo_icon(kind, ICON_SIZE), f"{name} ({AMMO_TYPES[kind].code})",
                    text, col_w=72)
            for kind, name, text in AMMO]