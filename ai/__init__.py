"""ai — боты: архетипы, подбор сборки, мозг. Не знает про окно и про пакет game."""
from .roster.archetypes import (
    Archetype, Skill, DEFAULT_SKILL, UNIVERSAL,
    ARCHETYPES, MIRROR_COLOR, mirror_archetype
)
from .roster.loadout import fit_loadout
from .brain import BotBrain
from .artillery_brain import ArtilleryBrain
from .factory import make_brain
from .bot import Bot
from .roster.counter import threat_profile, counter_multipliers
from .context import BotContext, PlanBudget
from .movement.nav_cache import TerrainNavCache
from .team.hazards import HazardBoard
from .team.squad import Squad
from .team.targeting import TargetSelector

__all__ = ["Archetype", "Skill", "DEFAULT_SKILL", "UNIVERSAL", "ARCHETYPES",
           "fit_loadout", "BotBrain", "ArtilleryBrain", "make_brain", "Bot",
           "threat_profile", "counter_multipliers", "HazardBoard",
           "PlanBudget", "TerrainNavCache", "BotContext", "Squad",
           "TargetSelector", "MIRROR_COLOR", "mirror_archetype"]