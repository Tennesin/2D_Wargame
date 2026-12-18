"""game/content/guide/common.py — общие помощники страниц инструкции."""
from ai.team.roles import Role
from inputs import key_label

def k(action):
    """Подпись клавиши действия (берётся из привязок, поэтому текст не устаревает)."""
    return key_label(action)

# Роли ботов в строю (ключи ai.team.roles.Role)
ROLE_RU = {
    Role.ANCHOR: "Таран фронта",
    Role.LINE: "Линия",
    Role.FLANKER: "Фланговый",
    Role.SUPPORT: "Поддержка",
    Role.ARTILLERY: "Артиллерия",
}