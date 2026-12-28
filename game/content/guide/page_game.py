"""Страница «Игра»."""
from ui import SectionHeader, IconRow, make_swatch_icon
from ...hud.artillery_warning import RED
from ...hud.colors import FILL
from ...hud.stun_indicator import COLOR as STUN_COLOR

def _row(color, title, text):
    return IconRow(make_swatch_icon(color), title, text, col_w=40)

def build():
    return [
        SectionHeader("Режимы"),
        IconRow(None, "Выживание",
                "Враги приходят раундами. Продержитесь как можно дольше."),
        IconRow(None, "Командный бой",
                "Уничтожьте вражескую команду. Если время вышло, побеждает тот, "
                "у кого осталось больше здоровья (в процентах)."),

        SectionHeader("Ваша техника"),
        IconRow(None, "ОБТ", "Башня вращается по кругу."),
        IconRow(None, "ПТ-САУ",
                "Бьёт сильнее, но орудие поворачивается мало: доворачивайте корпус."),
        IconRow(None, "Стоимость", "Чем дороже ваша машина, тем сильнее боты."),

        SectionHeader("Сигналы на экране"),
        _row(FILL, "Мигающий синий треугольник", "Отсюда сейчас появятся враги."),
        _row(RED, "Красный круг", "Сюда упадёт снаряд артиллерии. Уезжайте."),
        _row(STUN_COLOR, "Жёлтая полоска над танком",
             "Оглушение: танк не может ехать и стрелять."),
    ]