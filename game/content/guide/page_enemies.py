"""Страница «Враги»."""
from ai import ARCHETYPES, MIRROR_COLOR
from ui import IconRow, make_team_icon
from ...hud.colors import FILL
from ...hud.team_roster_link import SHAPE_OF, SHAPE_STAR

ENEMY_TEXTS = {
    "universal": "Средний во всём. Любит заходить в борт.",
    "scout": "Очень быстрый, но тонкий. Заезжает в корму.",
    "bunker": "Медленный, с огромным лбом. Бейте в борт или корму.",
    "destroyer": "Мощное орудие, слабые борта. Держится вдалеке.",
    "assault": "ПТ-САУ с толстым лбом. Рвётся вплотную, обходите сбоку.",
    "sniper": "ПТ-САУ, бьёт очень издалека. Почти без брони.",
    "artillery": "Стреляет навесом: стены и камни не спасают. Хрупкая, вблизи беспомощна.",
}

def build():
    items = [IconRow(make_team_icon(SHAPE_OF[key], 28, FILL), ARCHETYPES[key].name, text, col_w=40)
             for key, text in ENEMY_TEXTS.items()]
    items.append(IconRow(make_team_icon(SHAPE_STAR, 28, MIRROR_COLOR), "Копия",
                         "Командный бой: вражеская копия вашего танка.", col_w=40))
    return items