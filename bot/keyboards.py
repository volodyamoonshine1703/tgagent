from telegram import InlineKeyboardButton, InlineKeyboardMarkup


def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🤖 Автомодель", callback_data="model:auto"), InlineKeyboardButton("📊 Маршрут", callback_data="route:last")],
        [InlineKeyboardButton("🧩 Пресеты", callback_data="presets:list"), InlineKeyboardButton("⚙️ Настройки", callback_data="settings")],
        [InlineKeyboardButton("📈 Статистика", callback_data="stats"), InlineKeyboardButton("🧹 Очистить", callback_data="clear")],
    ])


def model_keyboard(ranked):
    rows = []
    for i, c in enumerate(ranked):
        rows.append([InlineKeyboardButton(f"{i+1}. {c.model_id[:32]}", callback_data=f"model:{i}")])
    rows.append([InlineKeyboardButton("♻️ Авто: запустить №1", callback_data="model:0")])
    return InlineKeyboardMarkup(rows)


def settings_keyboard(settings):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"temperature {settings.get('temperature')}", callback_data="set:temperature"), InlineKeyboardButton(f"top_p {settings.get('top_p')}", callback_data="set:top_p")],
        [InlineKeyboardButton(f"top_k {settings.get('top_k')}", callback_data="set:top_k"), InlineKeyboardButton(f"max_tokens {settings.get('max_tokens') or 'auto'}", callback_data="set:max_tokens")],
        [InlineKeyboardButton(f"freq {settings.get('frequency_penalty')}", callback_data="set:frequency_penalty"), InlineKeyboardButton(f"presence {settings.get('presence_penalty')}", callback_data="set:presence_penalty")],
        [InlineKeyboardButton(f"repeat {settings.get('repetition_penalty')}", callback_data="set:repetition_penalty"), InlineKeyboardButton(f"seed {settings.get('seed') if settings.get('seed') is not None else 'auto'}", callback_data="set:seed")],
        [InlineKeyboardButton("⬅️ Назад", callback_data="home")],
    ])
