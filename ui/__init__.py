"""ui — виджеты, панели, тулбар и HUD."""
from .theme import DELETE_BUTTON_COLORS, ACTIVE_BUTTON_COLORS
from .widgets import (Button, Checkbox, Slider, ScrollArea, SectionHeader, ParamRow, make_param_row,
                      StatsBlock, InfoText, ActionButton, ChoiceRow, ListBox, TextInput)
from .panel import Panel, SidePanel
from .hud import TankHud
from .info_card import InfoCard
from .ammo_bar import AmmoBar
from .guide_blocks import IconRow, AccordionRow, KeyRow, make_mouse_icon, make_swatch_icon
from .plate import draw_plate
from .minimap import MiniMap
from .upgrade_bar import UpgradeBar, CellView, OfferView
from .tank_panel import (
    TankPanel, SILHOUETTE_BOX, ModuleView, MODULE_OK, MODULE_BROKEN,
    MODULE_REPAIR, TERRAIN_PLAIN, TERRAIN_WATER, TERRAIN_MUD
)
from .upgrade_icons import make_upgrade_icon, CELL_ICON_PX
from .feed_icons import FeedIcon, FeedTone
from .damage_feed import DamageFeed, feed_zone
from .palette import PartPalette
from .team_icons import make_team_icon, make_dead_icon, make_cross_overlay, make_arrow_icon
from .team_roster import TeamRoster, RosterEntry
from .glyphs import make_glyph, make_keycap, make_hint_row
from .kill_feed import KillFeed, KILL_ICON_PX

__all__ = ["DELETE_BUTTON_COLORS", "ACTIVE_BUTTON_COLORS", "Button", "Checkbox", "Slider", "ScrollArea",
           "SectionHeader", "ParamRow", "make_param_row", "StatsBlock", "InfoText", "AmmoBar",
           "ActionButton", "Panel", "SidePanel", "TankHud", "InfoCard", "ChoiceRow", "IconRow",
           "KeyRow", "make_mouse_icon", "make_swatch_icon", "draw_plate", "ListBox", "TextInput",
           "MiniMap", "AccordionRow", "UpgradeBar", "CellView", "OfferView","TankPanel", "SILHOUETTE_BOX",
           "ModuleView", "MODULE_OK", "MODULE_BROKEN", "MODULE_REPAIR", "TERRAIN_PLAIN",
           "TERRAIN_WATER", "TERRAIN_MUD", "make_upgrade_icon", "CELL_ICON_PX",
           "FeedIcon", "FeedTone", "DamageFeed", "feed_zone", "PartPalette", "make_team_icon",
           "TeamRoster", "RosterEntry", "make_dead_icon", "make_cross_overlay", "make_arrow_icon",
            "make_glyph", "make_keycap", "make_hint_row", "KillFeed", "KILL_ICON_PX",]