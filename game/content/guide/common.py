"""game/content/guide/common.py — общие помощники страниц инструкции."""
from inputs import key_label

def k(action):
    """Подпись клавиши действия."""
    return key_label(action)