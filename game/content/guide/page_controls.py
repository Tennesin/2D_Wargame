"""Страница «Управление»."""
from inputs import Action, AMMO_HOTKEYS
from ui import SectionHeader, KeyRow, make_mouse_icon
from ...config import COMBAT_HOLD
from .common import k as _k

def build():
    combat = "Боевой режим (удерживать)." if COMBAT_HOLD else "Включить или выключить боевой режим."
    return [
        SectionHeader("Танк"),
        KeyRow([_k(Action.FORWARD), _k(Action.LEFT), _k(Action.BACKWARD), _k(Action.RIGHT)],
               "Движение."),
        KeyRow([make_mouse_icon()], "Прицеливание."),
        KeyRow([_k(Action.COMBAT)], combat + " Показывает пробитие, но перезарядка на 20% дольше."),
        KeyRow([make_mouse_icon("left")], "Огонь."),
        KeyRow([_k(a) for a in AMMO_HOTKEYS], "Выбор снаряда (не во время перезарядки)."),
        KeyRow([_k(Action.REPAIR)], "Починить сбитую гусеницу."),
        KeyRow([_k(Action.LOCK_TURRET)], "Зафиксировать башню."),

        SectionHeader("Камера и прочее"),
        KeyRow([make_mouse_icon("wheel")], "Приближение и отдаление."),
        KeyRow([_k(Action.TOGGLE_FREE_CAM), make_mouse_icon("right")],
               "Свободная камера, перетаскивание правой кнопкой."),
        KeyRow([_k(Action.TAKE_UPGRADE), _k(Action.DECLINE_UPGRADE)],
               "Взять улучшение или отказаться."),
        KeyRow([_k(Action.SPECTATE_PREV), _k(Action.SPECTATE_NEXT)],
               "После гибели: переключить союзника."),
        KeyRow([_k(Action.CANCEL)], "Выйти из боя."),
    ]