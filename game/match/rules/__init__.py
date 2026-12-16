"""match/rules — правила режимов: выживание и командный бой. Снаружи: from ..match.rules import make_rules"""
from ...state.modes import MODE_TEAM
from .base import GameRules, PlacementError
from .survival import SurvivalRules
from .team_battle import TeamBattleRules

__all__ = ["GameRules", "PlacementError", "SurvivalRules", "TeamBattleRules", "make_rules"]

def make_rules(session):
    """Правила партии по выбранному в сессии режиму."""
    if session.mode_key == MODE_TEAM:
        return TeamBattleRules(session)
    return SurvivalRules(session.prefs)