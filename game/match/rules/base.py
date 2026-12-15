"""game/match/rules/base.py — базовый класс правил режима."""

class GameRules:
    key = ""
    spawner = None       # у режимов без раундов None; его читает интерфейс через Match.spawner
    outcome = None       # None, пока бой идёт; затем "win" / "lose" / "draw"

    def setup(self, match):
        """Расстановка техники и подключение колбэков. Match зовёт это в конце __init__."""
        raise NotImplementedError

    def update(self, dt):
        """Правила одного кадра."""