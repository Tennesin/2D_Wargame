"""game/content/texts.py — тексты интерфейса игры (слой game)."""

# Главное меню
MENU_PLAY = "Играть"
MENU_MAPS = "Редактор карт"
MENU_CONSTRUCTOR = "Конструктор"
MENU_INSTRUCTION = "Инструкция"
MENU_SETTINGS = "Настройки"
MENU_STATS = "Статистика"
MENU_QUIT = "Выйти"

# Инструкция
INSTRUCTION_TITLE = "Инструкция"
GUIDE_EXPAND_HINT = "Нажмите на блок со стрелкой справа, чтобы раскрыть подробности."

# Настройки
SETTINGS_TITLE = "Настройки"
SETTINGS_TECH = "Технические"
SETTINGS_GAME = "Игра"
SETTINGS_FPS_LIMIT = "Лимит FPS"
SETTINGS_SHOW_FPS = "Показывать FPS в бою"
SETTINGS_ROCK_HURTS = "Урон танку от тарана камня"
SETTINGS_ROCK_HURTS_HINT = "Удар о сдвигаемый камень наносит урон самой технике. Относится и к ботам."
SETTINGS_FRIENDLY_FIRE = "Урон по союзникам"
SETTINGS_FRIENDLY_FIRE_HINT = ("Осколки фугаса задевают и стрелявшего, а боты ранят друг друга осколками "
                               "и тараном. Прямые попадания снарядов по своим не засчитываются.")
SETTINGS_SAVE = "Сохранить"
BACK = "Назад"

# Новая игра
NEWGAME_TITLE = "Новая игра"
NEWGAME_MAP = "Карта"
NEWGAME_WIDTH = "Ширина карты"
NEWGAME_LENGTH = "Длина карты"
NEWGAME_TANK = "Ваша техника"
NEWGAME_START = "В бой"
NEWGAME_ENEMIES = "Враги: архетипы"
NEWGAME_ENEMIES_HINT = "Появляются только отмеченные типы. Минимум один."
NEWGAME_LOCKED_NOTE = "последний"
NEWGAME_SIZE = "Размер карты"
NEWGAME_RANDOM = "Случайная карта (сид)"
NEWGAME_RANDOM_NOTE = "случайный мир, размер по ползункам"
NEWGAME_SEED_BTN = "Новый сид"
NEWGAME_SEED = "Сид: {seed}"
NEWGAME_NO_PREVIEW = "Нет превью"
NEWGAME_MAP_HINT = ("Размер задаётся отдельно по ширине и длине. В выживании игрок появляется в центре карты, "
                    "в командном бою команды стартуют на противоположных сторонах.")
NEWGAME_FILE_INFO = ("Размер задан в файле карты: {w}×{l} м. Ползунки здесь не действуют. "
                     "Стартовые точки зависят от режима.")
NEWGAME_MODE = "Режим игры"
NEWGAME_MODE_ROW = "Тип партии"
NEWGAME_MODE_SURVIVAL = "Выживание"
NEWGAME_MODE_TEAM = "Командный бой"

# Подсказки над HUD
DEATH_TITLE = "Машина уничтожена"
DEATH_HINT = "{key} — итоги боя"
DEATH_HINT_LEAVE = "{key} — выйти из боя"
TRACK_RU = {"left": "левая", "right": "правая"}

# Раунды
ROUND_LABEL = "Раунд {n}"
ROUND_TIME_FMT = "{t} с"
ROUND_NO_TIME = "—"

# Прочее
DISTANCE_FMT = "{:.0f} м"
ZONE_RU = {"front": "в лоб", "side": "в борт", "rear": "в корму"}
MODULE_ON = {"left": "гусенице", "right": "гусенице", "screen": "экране"}

# Статистика и итоги боя
STATS_TITLE = "Статистика"
RESULT_TITLE = "Итоги боя"
RESULT_AGAIN = "Играть снова"
RESULT_TO_MENU = "В меню"
STATS_NONE = "Нет данных"
STATS_TOTAL = "Всего"
STATS_RECORD_MARK = " рекорд!"

STATS_SEC_GENERAL = "Общее"
STATS_MATCHES = "Сыграно матчей"
STATS_SEC_ROUNDS = "Раунды"
STATS_ROUNDS = "Пройдено раундов"
STATS_SEC_DAMAGE = "Нанесённый урон"
STATS_BY_SHOTS = "Выстрелами"
STATS_BY_RAM = "Тараном"
STATS_SEC_KILLS = "Уничтожено врагов"
STATS_SEC_FIRE = "Стрельба"
STATS_ACCURACY = "Точность"
STATS_HITS = "Попаданий с уроном"
STATS_SHOTS = "Выпущено снарядов"
STATS_SEC_AMMO = "Снаряды по видам"
STATS_SEC_TAKEN = "Полученный урон"
STATS_FROM_SHOTS = "От выстрелов"
STATS_FROM_RAM = "От тарана"
STATS_SEC_SOURCES = "Больше всего урона нанесли"
STATS_SEC_RECORDS = "Рекорды"
STATS_REC_ROUNDS = "Раундов за матч"
STATS_REC_DAMAGE = "Урона за матч"
STATS_REC_KILLS = "Врагов за матч"

STATS_TIME = "Время в бою"
STATS_DISTANCE = "Пройдено"
STATS_MISSES = "Промахов"
STATS_BEST_HIT = "Самый сильный выстрел"
STATS_RIC_OWN = "Рикошетов ваших снарядов"
STATS_RIC_ARMOR = "Рикошетов от вашей брони"
STATS_SEC_CONTROL = "Оглушения и гусеницы"
STATS_STUNS_DEALT = "Врагов оглушено"
STATS_STUNS_TAKEN = "Вас оглушили"
STATS_TRACKS_BROKEN = "Гусениц сбито у врагов"
STATS_TRACKS_LOST = "Ваших гусениц сбито"
STATS_TRACKS_REPAIRED = "Гусениц починено"
STATS_SEC_LOOT = "Добыча"
STATS_WRECKS = "Обломков подобрано"
STATS_HEALED = "Восстановлено HP"
STATS_UPGRADES_TAKEN = "Улучшений взято"
STATS_SEC_UPGRADES = "Улучшения по видам"
STATS_REC_BEST_HIT = "Самый сильный выстрел"
STATS_REC_TIME = "Время в бою за матч"

AMMO_RU = {"AP": "Бронебойные", "HEAT": "Кумулятивные",
           "HESH": "HESH", "HE": "Осколочно-фугасные"}

# Список карт
MAPS_TITLE = "Карты"
MAPS_EMPTY = "Нет карт"
MAPS_NEW = "Новая карта"
MAPS_OPEN = "Загрузить карту"
MAPS_DELETE = "Удалить"
MAPS_DELETE_SURE = "Точно удалить?"
MAPS_CONFIRM = "Нажмите «Удалить» ещё раз, чтобы стереть карту навсегда"
MAPS_DELETED = "Карта удалена"
MAPS_DELETE_FAILED = "Не удалось удалить файл"
MAPS_LOAD_FAILED = "Не удалось прочитать карту: файл повреждён"
MAPS_KIND = {"natural": "естественная", "empty": "пустая"}
MAPS_INFO = "{w}×{l} м, {kind}"

# Новая карта
NEWMAP_TITLE = "Новая карта"
NEWMAP_SIZE = "Размер"
NEWMAP_WIDTH = "Ширина карты"
NEWMAP_LENGTH = "Длина карты"
NEWMAP_TYPE = "Заполнение"
NEWMAP_MODE = "Тип карты"
NEWMAP_NATURAL = "Естественная"
NEWMAP_EMPTY = "Пустая"
NEWMAP_HINT = ("Естественная: озёра, грязь и камни по случайному сиду, всё это потом можно менять. "
               "Пустая: ровная трава без объектов. Размер задаётся отдельно по ширине и длине.")
NEWMAP_CREATE = "Создать"

# Редактор карт
EDITOR_SAVE = "Сохранить"
EDITOR_EXIT = "Выйти"
EDITOR_CANCEL = "Отмена"
EDITOR_NAME_HINT = "Название карты"
EDITOR_SAVE_TITLE = "Сохранение карты"
EDITOR_SAVE_ASK = "Введите название карты. Оно же станет именем файла."
EDITOR_OVERWRITE_TITLE = "Такая карта уже есть"
EDITOR_OVERWRITE_ASK = "Карта «{name}» уже существует. Заменить её?"
EDITOR_REPLACE = "Заменить"
EDITOR_OTHER_NAME = "Другое имя"
EDITOR_LEAVE_TITLE = "Выход из редактора"
EDITOR_LEAVE_ASK = "Карта «{name}» не сохранена. Сохранить перед выходом?"
EDITOR_LEAVE_DROP = "Не сохранять"
EDITOR_SAVED = "Карта сохранена: {file}"
EDITOR_SAVE_FAILED = "Не удалось сохранить карту"
EDITOR_NOTHING = "Нечего сохранять"
EDITOR_HINT = "WASD / ПКМ — камера, колесо — зум, Ctrl+S — сохранить"
EDITOR_START = "Старт"

# Загрузка
LOADING_STARTUP = "Запуск игры"
LOADING_TITLE = "Загрузка"
LOADING_MAP = "Создание карты"
LOADING_BATTLE = "Подготовка боя"
LOADING_SCENERY = "Прорисовка местности"
LOADING_EDITOR = "Открытие редактора"

# Улучшения
UPGRADE_NEW = "Новое: {effect}"
UPGRADE_LEVEL = "Уровень {a} → {b}: {effect}"
UPGRADE_REPLACE = "Все ячейки заняты. Выберите ячейку для замены. {effect}"
UPGRADE_TAKE = "Взять [{key}]"
UPGRADE_DECLINE = "Отказаться [{key}]"

# Командный бой
TEAM_GO = "В бой!"
TEAM_READY = "Приготовьтесь"
TEAM_WIN_TIME = "Победа! Время вышло, у вашей команды больше здоровья"
TEAM_LOSE_TIME = "Поражение: время вышло, у противника больше здоровья"
TEAM_DRAW_TIME = "Ничья: время вышло"
PAUSE_ASK_TEAM = "Выйти из боя? Он засчитается как поражение."
MIRROR_LABEL = "Копия"
TEAM_ALLY_TITLE = "Союзник: {name}"
TEAM_ENEMY_TITLE = "Враг: {name}"
TEAM_MIRROR_TITLE = "Враг: копия вашего танка"
TEAM_WIN = "Победа! Все враги уничтожены"
TEAM_LOSE = "Поражение: ваша команда уничтожена"
TEAM_DRAW = "Ничья: обе команды уничтожены"
TEAM_OUTCOME_HINT = "{key} — итоги боя"
NEWGAME_NO_ROOM = "Не хватило места: уменьшите команды или смените карту"

# Пауза
PAUSE_TITLE = "Выход из боя"
PAUSE_ASK = "Вы уверены, что хотите выйти?"
PAUSE_YES = "Да"
PAUSE_NO = "Нет"

# Наблюдение за союзником (командный бой)
SPECTATE_TITLE = "Наблюдение: {name}"
SPECTATE_SWITCH = "{prev} / {next} — переключить союзника"

# Исход в статистике
STATS_SEC_OUTCOME = "Итог боя"
STATS_OUTCOME = "Исход"
STATS_WINS = "Побед"
STATS_LOSSES = "Поражений"
STATS_DRAWS = "Ничьих"
OUTCOME_RU = {"win": "Победа", "lose": "Поражение", "draw": "Ничья"}

# Статистика по режимам
STATS_SEC_BATTLE = "Бой"
STATS_WINRATE = "Доля побед"
STATS_TITLE_MODE = "Статистика: {mode}"
RESULT_TITLE_MODE = "Итоги боя: {mode}"
MODE_RU = {"survival": "Выживание", "team": "Командный бой"}

# Плашка отряда и лента событий командного боя
ROSTER_HP = "Здоровье"
ROSTER_RELOAD = "Перезарядка"
ROSTER_READY = "готово"
ROSTER_STATE = "Состояние"
ROSTER_DEAD = "уничтожен"
TEAM_EVENT_ALLY = "Союзник «{name}» уничтожен"
TEAM_EVENT_FOE = "Враг «{name}» уничтожен"
TEAM_EVENT_PLAYER = "Ваш танк уничтожен"