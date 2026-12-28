"""Страница «Дропы»."""
from ai import ARCHETYPES
from engine import shade_color
from inputs import Action
from ui import SectionHeader, InfoText, IconRow, make_swatch_icon, make_upgrade_icon
from ...match.loot.params import WRECK_HOLD_S, WRECK_LIFE_S, UPGRADE_LIFE_S, UPGRADE_MIN_ROUND
from ...match.loot.upgrades import UPGRADES, SLOT_COUNT
from ...view.loot_view import HEAL, UPG_RING
from .common import k as _k

def build():
    items = [
        InfoText("Дропы есть только в режиме «Выживание»."),
        IconRow(make_swatch_icon(HEAL), "Обломки",
                f"Постойте в круге {WRECK_HOLD_S:g} с, чтобы восстановить здоровье и гусеницы. "
                f"Лежат {WRECK_LIFE_S:g} с. Чем толще был враг, тем больше лечение.", col_w=40),
        IconRow(make_swatch_icon(UPG_RING), "Улучшения",
                f"С {UPGRADE_MIN_ROUND}-го раунда могут выпасть с последнего врага. "
                f"Лежат {UPGRADE_LIFE_S:g} с. Наедьте и нажмите {_k(Action.TAKE_UPGRADE)}. "
                f"Ячеек всего {SLOT_COUNT}, повторное улучшение повышает уровень.", col_w=40),
        SectionHeader("Какие бывают"),
    ]
    for key, d in UPGRADES.items():
        arch = ARCHETYPES[key]
        icon = make_upgrade_icon(d.icon, (32, 32), 2, bg=shade_color(arch.color, 0.55))
        levels = " / ".join(f"{b * 100:g}%" for b in d.bonus)
        items.append(IconRow(icon, d.title,
                             f"{d.label}: {levels}. Падает с врага «{arch.name}».", col_w=40))
    return items