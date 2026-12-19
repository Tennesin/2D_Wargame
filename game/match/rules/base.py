"""game/match/rules/base.py — базовый класс правил режима."""

class PlacementError(RuntimeError):
    """На карте не нашлось места для расстановки техники."""

class GameRules:
    key = ""
    spawner = None       # у режимов без раундов None; его читает интерфейс через Match.spawner
    outcome = None       # None, пока бой идёт; затем "win" / "lose" / "draw"
    frozen = False       # True: техника не ездит и не стреляет (отсчёт, конец боя)

    def setup(self, match):
        """Расстановка техники и подключение колбэков. Match зовёт это в конце __init__."""
        raise NotImplementedError

    def update(self, dt):
        """Правила одного кадра."""

    def is_finished(self, player):
        """Пора ли записывать партию в статистику."""
        return self.outcome is not None

    def final_outcome(self):
        """Исход для статистики, если партию закрывают прямо сейчас."""
        return self.outcome

    def interest_point(self, team, fleet):
        """Куда команде team логично идти искать противника, пока тот не замечен. None: подсказки нет."""
        return None