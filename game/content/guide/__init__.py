"""content/guide — страницы инструкции."""
from .page_controls import build as _controls
from .page_game import build as _game
from .page_enemies import build as _enemies
from .page_ammo import build as _ammo
from .page_hits import build as _hits
from .page_remains import build as _remains

PAGES = [
    ("Управление", _controls),
    ("Игра", _game),
    ("Враги", _enemies),
    ("Снаряды", _ammo),
    ("Попадания", _hits),
    ("Дропы", _remains),
]

def build_page(index):
    """Свежий список блоков страницы с номером index."""
    return PAGES[index][1]()