"""Страница «Попадания»."""
from combat import RICOCHET_ANGLE
from combat.aim import C_YES, C_CHANCE, C_NO
from inputs import Action
from ui import SectionHeader, IconRow, make_swatch_icon
from .common import k as _k

def _row(color, title, text):
    return IconRow(make_swatch_icon(color), title, text, col_w=40)

def build():
    return [
        SectionHeader("Подсказка у прицела"),
        _row(C_YES, "Зелёный", "Полный урон."),
        _row(C_CHANCE, "Жёлтый", "Урон ослаблен или пройдут только осколки."),
        _row(C_NO, "Красный", "Урона не будет: смените снаряд, угол или цель."),

        SectionHeader("Как пробивать"),
        IconRow(None, "Слабые места", "Борт и корма тоньше лба."),
        IconRow(None, "Угол",
                f"Чем косее удар, тем толще броня. Больше {RICOCHET_ANGLE:.0f}° — рикошет "
                "бронебойного. Свой корпус тоже полезно ставить под углом."),
        IconRow(None, "Гусеницы",
                f"Выстрел в край гусеницы может её сбить. Свою чините клавишей {_k(Action.REPAIR)}."),
        IconRow(None, "Таран",
                "Сильный удар наносит урон обоим. Тяжёлый танк страдает меньше."),
    ]