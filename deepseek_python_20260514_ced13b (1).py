import telebot
from telebot.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
import random
import json
import time
import os
import threading
from datetime import datetime, timedelta, timezone
from functools import wraps

# ==================== НАСТРОЙКИ ====================
TOKEN = '8858623451:AAFHsW7vUFOPEaQkgkyuWzo2l29jmvq0ZSI'  # Замените на свой токен
ADMIN_PASSWORD = '1833'
GROUP_LINK = 'https://t.me/lossbotix_news'
OWNER_LINK = '@lollywhatme'

bot = telebot.TeleBot(TOKEN, parse_mode='HTML')
db_lock = threading.Lock()
MOSCOW_TZ = timezone(timedelta(hours=3))

def now_moscow():
    return datetime.now(MOSCOW_TZ)

# ==================== ИНИЦИАЛИЗАЦИЯ ФАЙЛОВ ====================
def init_files():
    if not os.path.exists('db.json'):
        with open('db.json', 'w', encoding='utf-8') as f:
            json.dump({}, f)
    if not os.path.exists('promocodes.json'):
        with open('promocodes.json', 'w', encoding='utf-8') as f:
            json.dump({}, f)
    if not os.path.exists('admin_log.json'):
        with open('admin_log.json', 'w', encoding='utf-8') as f:
            json.dump([], f)

init_files()

# ==================== БАЗА ДАННЫХ ====================
try:
    with db_lock:
        with open('db.json', 'r', encoding='utf-8') as f:
            users = json.load(f)
except:
    users = {}

def save_db():
    with db_lock:
        with open('db.json', 'w', encoding='utf-8') as f:
            json.dump(users, f, indent=4, ensure_ascii=False)

def get_user(user_id):
    user_id = str(user_id)
    if user_id not in users:
        users[user_id] = {
            "balance_ls": 1000000,
            "balance_obf": 0,
            "vip": "Нет",
            "vip_until": None,
            "muted": False,
            "banned": False,
            "bp_level": 0,
            "bp_xp": 0,
            "bp_premium": False,
            "bp_rewards": [],
            "bp_premium_rewards": [],
            "games_played": 0,
            "daily_bonus_time": None,
            "bonus_time": None,
            "last_chest_time": None,
            "admin": False,
            "current_chest_game": None,
            "car": None,
            "car_plates": [],
            "rental_car": None,
            "bank_deposit": {"amount": 0, "days_left": 0, "start_date": None, "percent": 5, "last_update": None},
            "container_claimed": False,
            "container_date": None,
            "taxi_cooldown": None,
            "achievements": [],
            "daily_quests": {"date": None, "completed": False, "reward_taken": False}
        }
        save_db()
    return users[user_id]

# ==================== ДЕКОРАТОРЫ ПРОВЕРОК ====================
def not_banned(func):
    @wraps(func)
    def wrapper(message, *args, **kwargs):
        user_id = message.from_user.id
        if get_user(user_id).get('banned', False):
            bot.reply_to(message, "❌ Вы забанены и не можете использовать команды.")
            return
        return func(message, *args, **kwargs)
    return wrapper

def not_muted(func):
    @wraps(func)
    def wrapper(message, *args, **kwargs):
        user_id = message.from_user.id
        if get_user(user_id).get('muted', False):
            bot.reply_to(message, "🔇 Вы замьючены и не можете играть.")
            return
        return func(message, *args, **kwargs)
    return wrapper

def check_vip_expired(user_id):
    user = get_user(user_id)
    if user['vip'] != "Нет" and user['vip_until']:
        try:
            if now_moscow() > datetime.fromisoformat(user['vip_until']):
                user['vip'] = "Нет"
                user['vip_until'] = None
                save_db()
                return True
        except:
            user['vip'] = "Нет"
            user['vip_until'] = None
            save_db()
    return False

# ==================== ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ ====================
def format_number(num):
    return f"{num:,}".replace(",", " ")

def get_vip_multiplier(user):
    if user['vip'] == "Silver": return 1.05
    if user['vip'] == "Gold": return 1.1
    if user['vip'] == "Premium": return 1.15
    return 1.0

def get_fair_random(min_val, max_val, seed_salt=""):
    seed = int(time.time() * 1000) + hash(seed_salt)
    random.seed(seed)
    result = random.randint(min_val, max_val)
    random.seed()
    return result

def add_xp(user_id, xp):
    user = get_user(user_id)
    user['bp_xp'] += xp
    level_up = False
    while user['bp_xp'] >= 100:
        user['bp_xp'] -= 100
        user['bp_level'] += 1
        level_up = True
        if user['bp_level'] > 50:
            user['bp_level'] = 50
            user['bp_xp'] = 0
            break
        reward_ls = 5000 * user['bp_level']
        user['balance_ls'] += reward_ls
        if user['bp_level'] not in user['bp_rewards']:
            user['bp_rewards'].append(user['bp_level'])
            bot.send_message(int(user_id), f"🎖️ Battle Pass уровень {user['bp_level']} достигнут! +{format_number(reward_ls)} LS")
        if user.get('bp_premium', False) and user['bp_level'] not in user.get('bp_premium_rewards', []):
            reward_obf = 100 * user['bp_level']
            user['balance_obf'] += reward_obf
            user.setdefault('bp_premium_rewards', []).append(user['bp_level'])
            bot.send_message(int(user_id), f"💎 Premium Battle Pass: +{reward_obf} ОБФ за уровень {user['bp_level']}")
    if level_up:
        save_db()
    else:
        save_db()

def log_admin_action(admin_id, action, target_id=None, details=""):
    log_entry = {
        "timestamp": now_moscow().isoformat(),
        "admin_id": admin_id,
        "action": action,
        "target_id": target_id,
        "details": details
    }
    try:
        with open('admin_log.json', 'r', encoding='utf-8') as f:
            logs = json.load(f)
    except:
        logs = []
    logs.append(log_entry)
    with open('admin_log.json', 'w', encoding='utf-8') as f:
        json.dump(logs, f, indent=4, ensure_ascii=False)

def add_game_played(user_id):
    user = get_user(user_id)
    user['games_played'] += 1
    update_quest_progress(user_id, "games", 1)
    check_achievements(user_id)
    save_db()

# ==================== КЛАВИАТУРЫ ====================
def main_menu(user_id):
    user = get_user(user_id)
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    keyboard.add(KeyboardButton('👤 Профиль'), KeyboardButton('🎲 Игры'))
    keyboard.add(KeyboardButton('🔥 Battle Pass'), KeyboardButton('🛒 Донат'))
    if user['vip'] != "Нет":
        keyboard.add(KeyboardButton('💎 VIP-Привилегии'))
    keyboard.add(KeyboardButton('🏎️ Автосалон'), KeyboardButton('🏦 Банк'))
    keyboard.add(KeyboardButton('🎁 Контейнер'), KeyboardButton('📜 Достижения'))
    keyboard.add(KeyboardButton('📋 Ежедневные задания'))
    return keyboard

def games_menu():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    keyboard.add(KeyboardButton('🎰 Рулетка — инструкция'))
    keyboard.add(KeyboardButton('💎 Дабл — инструкция'))
    keyboard.add(KeyboardButton('🎲 Кости (мультиплеер) — инструкция'))
    keyboard.add(KeyboardButton('🎰 Слоты — инструкция'))
    keyboard.add(KeyboardButton('✊ КНБ — инструкция'))
    keyboard.add(KeyboardButton('🔢 Угадай — инструкция'))
    keyboard.add(KeyboardButton('🔙 Назад'))
    return keyboard

def donate_menu():
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    keyboard.add(KeyboardButton('💎 VIP STATUS'))
    keyboard.add(KeyboardButton('🔙 Назад'))
    return keyboard

# ==================== ГЛОБАЛЬНЫЕ ДАННЫЕ ДЛЯ ИГР ====================
active_roulettes = {}
active_doubles = {}
active_dice_games = {}

def safe_delete_game(chat_id, game_type):
    if game_type == 'roulette' and chat_id in active_roulettes:
        game = active_roulettes[chat_id]
        if 'timer' in game and game['timer'] and game['timer'].is_alive():
            game['timer'].cancel()
        del active_roulettes[chat_id]
    elif game_type == 'double' and chat_id in active_doubles:
        game = active_doubles[chat_id]
        if 'timer' in game and game['timer'] and game['timer'].is_alive():
            game['timer'].cancel()
        del active_doubles[chat_id]
    elif game_type == 'dice' and chat_id in active_dice_games:
        del active_dice_games[chat_id]

def finish_roulette(chat_id):
    if chat_id not in active_roulettes:
        return
    game = active_roulettes[chat_id]
    winning_number = get_fair_random(1, 36, f"roulette_group_{chat_id}")
    results = []
    for uid, data in game['players'].items():
        user = get_user(uid)
        if data['number'] == winning_number:
            win = int(data['bet'] * 30 * get_vip_multiplier(user))
            user['balance_ls'] += win
            add_xp(uid, 10)
            results.append(f"<a href='tg://user?id={uid}'>id{uid}</a> — выиграл {format_number(win)} LS")
        else:
            results.append(f"<a href='tg://user?id={uid}'>id{uid}</a> — проиграл {format_number(data['bet'])} LS")
        add_game_played(uid)   # увеличиваем счётчик игр
    save_db()
    text = f"🎰 РУЛЕТКА — выпало число {winning_number}\n\n" + "\n".join(results)
    bot.send_message(chat_id, text)
    safe_delete_game(chat_id, 'roulette')

def finish_double(chat_id):
    if chat_id not in active_doubles:
        return
    game = active_doubles[chat_id]
    possible = [2,3,5]
    idx = get_fair_random(0,2, f"double_group_{chat_id}")
    res_mult = possible[idx]
    results = []
    for uid, data in game['players'].items():
        user = get_user(uid)
        if data['choice'] == f"x{res_mult}":
            win = int(data['bet'] * res_mult * (1.1 if user['vip'] in ["Gold","Premium"] else 1.0))
            user['balance_ls'] += win
            add_xp(uid, 10)
            results.append(f"<a href='tg://user?id={uid}'>id{uid}</a> — выиграл {format_number(win)} LS")
        else:
            results.append(f"<a href='tg://user?id={uid}'>id{uid}</a> — проиграл {format_number(data['bet'])} LS")
        add_game_played(uid)
    save_db()
    text = f"💎 ДАБЛ — множитель x{res_mult}\n\n" + "\n".join(results)
    bot.send_message(chat_id, text)
    safe_delete_game(chat_id, 'double')

def start_dice_game(chat_id):
    game = active_dice_games.get(chat_id)
    if not game or game['status'] != 'waiting':
        return
    game['status'] = 'playing'
    players = list(game['players'].items())
    if len(players) < game['required_players']:
        bot.send_message(chat_id, "❌ Недостаточно игроков для начала игры. Ставки возвращены.")
        for uid, data in players:
            user = get_user(uid)
            user['balance_ls'] += data['bet']
        save_db()
        safe_delete_game(chat_id, 'dice')
        return
    rolls = []
    for uid, data in players:
        roll = get_fair_random(1, 6, f"dice_multi_{chat_id}_{uid}")
        rolls.append((uid, roll, data['bet']))
        bot.send_message(chat_id, f"<a href='tg://user?id={uid}'>id{uid}</a> выбросил {roll}")
    max_roll = max(r[1] for r in rolls)
    winners = [r for r in rolls if r[1] == max_roll]
    total_bank = sum(r[2] for r in rolls)
    win_per_winner = total_bank // len(winners)
    for uid, roll, bet in winners:
        user = get_user(uid)
        user['balance_ls'] += win_per_winner
        add_xp(uid, 10)
        bot.send_message(chat_id, f"🏆 Победитель: <a href='tg://user?id={uid}'>id{uid}</a> — выигрыш {format_number(win_per_winner)} LS")
        add_game_played(uid)
    # Проигравшим тоже добавляем game_played
    for uid, _, _ in rolls:
        if uid not in [w[0] for w in winners]:
            add_game_played(uid)
    save_db()
    safe_delete_game(chat_id, 'dice')

# ==================== ОБРАБОТЧИКИ КОМАНД ====================
@bot.message_handler(commands=['start', 'help', 'помощь'])
def send_welcome(message):
    user_id = message.from_user.id
    get_user(user_id)
    help_text = f"""
🚀 <b>ДОБРО ПОЖАЛОВАТЬ В ИГРОВОЙ БОТ!</b> 🚀

🎮 <b>ДОСТУПНЫЕ ИГРЫ (ТОЛЬКО В ГРУППОВЫХ ЧАТАХ):</b>
• 🎲 <b>Кости (мультиплеер)</b> — <code>кости [сумма] [игроков]</code>
    Присоединиться: <code>кости присоединиться [сумма]</code>
• 🎰 <b>Рулетка</b> — <code>р [сумма] [число]</code> (выигрыш x30)
• 💎 <b>Дабл</b> — <code>дбл [сумма] [x2/x3/x5]</code>
• 🎰 <b>Слоты</b> — <code>/слоты [сумма]</code> (работает везде)
• ✊ <b>КНБ</b> — <code>/кнб [камень/ножницы/бумага] [сумма]</code>
• 🔢 <b>Угадай число</b> — <code>/угадай [1-10] [сумма]</code>

💰 <b>БОНУСЫ:</b>
• Ежедневный: 150 000 LS (раз в 24ч)
• Часовой: 50 000 LS (раз в час)

🏧 <b>СИСТЕМЫ:</b>
• <code>топ</code> / <code>топ обф</code> — рейтинги
• <code>дать [сумма]</code> — передать LS (ответить на сообщение)
• <code>перевод [сумма]</code> — передать ОБФ
• <code>таксовать</code> — заработать на своей машине
• <code>аренда [машина] [дни]</code> — взять авто в аренду
• <code>моя машина</code> — управление номерами
• <code>банк положить [сумма] [дни]</code> — депозит 5% в день
• <code>контейнер</code> — раз в день 15:00-15:15 МСК
• <code>достижения</code> — просмотр ачивок
• <code>ежедневки</code> — ежедневные задания

✨ <b>ПРОМОКОДЫ</b>: <code>промо [код]</code>

⚙️ <b>БЫСТРЫЕ КОМАНДЫ:</b>
<code>б</code> или <code>Б</code> — профиль
<code>/профиль</code> — тоже профиль
<code>/bp</code> — Battle Pass
<code>/ежедневный</code> — ежедневный бонус
<code>/часовой</code> — часовой бонус

📢 <b>Новости и раздачи:</b> {GROUP_LINK}
👑 <b>Владелец:</b> {OWNER_LINK}
    """
    bot.send_message(message.chat.id, help_text, reply_markup=main_menu(user_id))

@bot.message_handler(commands=['профиль'])
@bot.message_handler(func=lambda m: m.text == "👤 Профиль" or m.text.strip().lower() in ['б', 'b'])
@not_banned
def profile(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    check_vip_expired(user_id)
    car_info = "Нет машины"
    if user.get('car'):
        car_info = f"{user['car']['name']} (№{user['car'].get('plate','XXX')})"
    elif user.get('rental_car'):
        car_info = f"{user['rental_car']['name']} (аренда)"
    text = f"""
👤 <b>ПРОФИЛЬ ИГРОКА</b>
🆔 <code>id{user_id}</code>
💎 VIP: <b>{user['vip']}</b>
💰 LS: <b>{format_number(user['balance_ls'])}</b>
💎 ОБФ: <b>{user['balance_obf']}</b>
🔥 Battle Pass: <b>{user['bp_level']}/50</b> (XP: {user['bp_xp']}/100)
🎲 Игр сыграно: <b>{user['games_played']}</b>
🚗 Машина: <b>{car_info}</b>
🏦 Депозит: <b>{format_number(user['bank_deposit']['amount'])} LS</b> (осталось дней: {user['bank_deposit']['days_left']})
    """
    keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    if can_get_daily_bonus(user_id):
        keyboard.add(KeyboardButton('🎁 Ежедневный бонус'))
    if can_get_bonus(user_id):
        keyboard.add(KeyboardButton('🎉 Бонус'))
    keyboard.add(KeyboardButton('🔙 Назад'))
    bot.send_message(message.chat.id, text, reply_markup=keyboard)

@bot.message_handler(commands=['bp'])
@bot.message_handler(func=lambda m: m.text == "🔥 Battle Pass")
def battle_pass_menu(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    text = f"🔥 <b>BATTLE PASS</b>\n\nУровень: {user['bp_level']}/50\nОпыт: {user['bp_xp']}/100\nПремиум: {'Да' if user.get('bp_premium') else 'Нет'}\n\n<b>Награды:</b>\n• Обычный: 5000×уровень LS\n• Премиум: +100×уровень ОБФ\n\nКупить премиум BP за 500 ОБФ: /buy_bp"
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=['buy_bp'])
@not_banned
def buy_battlepass(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    if user.get('bp_premium'):
        bot.send_message(message.chat.id, "❌ Премиум уже куплен.")
        return
    if user['balance_obf'] < 500:
        bot.send_message(message.chat.id, "❌ Нужно 500 ОБФ.")
        return
    user['balance_obf'] -= 500
    user['bp_premium'] = True
    for level in range(1, user['bp_level']+1):
        if level not in user.get('bp_premium_rewards', []):
            reward_obf = 100 * level
            user['balance_obf'] += reward_obf
            user.setdefault('bp_premium_rewards', []).append(level)
    save_db()
    bot.send_message(message.chat.id, "✅ Премиум Battle Pass активирован! Все пропущенные награды выданы.")

@bot.message_handler(commands=['ежедневный'])
@bot.message_handler(func=lambda m: m.text == "🎁 Ежедневный бонус")
@not_banned
def daily_bonus(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    if can_get_daily_bonus(user_id):
        user['balance_ls'] += 150000
        user['daily_bonus_time'] = now_moscow().isoformat()
        save_db()
        bot.send_message(message.chat.id, "✅ <b>Ежедневный бонус получен: 150 000 LS</b>")
        update_quest_progress(user_id, "earn", 150000)
    else:
        last = datetime.fromisoformat(user['daily_bonus_time'])
        next_time = last + timedelta(hours=24)
        remain = next_time - now_moscow()
        hours = remain.seconds // 3600
        minutes = (remain.seconds % 3600) // 60
        bot.send_message(message.chat.id, f"❌ Следующий бонус через <b>{hours}ч {minutes}мин</b>")

@bot.message_handler(commands=['часовой'])
@bot.message_handler(func=lambda m: m.text == "🎉 Бонус")
@not_banned
def hourly_bonus(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    if can_get_bonus(user_id):
        user['balance_ls'] += 50000
        user['bonus_time'] = now_moscow().isoformat()
        save_db()
        bot.send_message(message.chat.id, "✅ <b>Часовой бонус получен: 50 000 LS</b>")
        update_quest_progress(user_id, "earn", 50000)
    else:
        last = datetime.fromisoformat(user['bonus_time'])
        next_time = last + timedelta(hours=1)
        remain = next_time - now_moscow()
        minutes = remain.seconds // 60
        bot.send_message(message.chat.id, f"❌ Следующий бонус через <b>{minutes}мин</b>")

def can_get_daily_bonus(user_id):
    user = get_user(user_id)
    if not user['daily_bonus_time']:
        return True
    try:
        last_bonus = datetime.fromisoformat(user['daily_bonus_time'])
        return now_moscow() - last_bonus >= timedelta(hours=24)
    except:
        user['daily_bonus_time'] = None
        save_db()
        return True

def can_get_bonus(user_id):
    user = get_user(user_id)
    if not user['bonus_time']:
        return True
    try:
        last_bonus = datetime.fromisoformat(user['bonus_time'])
        return now_moscow() - last_bonus >= timedelta(hours=1)
    except:
        user['bonus_time'] = None
        save_db()
        return True

@bot.message_handler(func=lambda m: m.text == "🎲 Игры")
def games(message):
    bot.send_message(message.chat.id, "🎲 <b>ВЫБЕРИТЕ ИГРУ:</b>\n(Рулетка, Дабл, Кости работают ТОЛЬКО в группах!)", reply_markup=games_menu())

@bot.message_handler(func=lambda m: m.text in ["🎰 Рулетка — инструкция", "💎 Дабл — инструкция", "🎲 Кости (мультиплеер) — инструкция", "🎰 Слоты — инструкция", "✊ КНБ — инструкция", "🔢 Угадай — инструкция"])
def game_instructions(message):
    if message.text == "🎰 Рулетка — инструкция":
        bot.send_message(message.chat.id, "🎰 <b>Правила рулетки</b>\nКоманда: <code>р [сумма] [число от 1 до 36]</code>\nВыигрыш: x30 от ставки.\nИгра длится 60 секунд, присоединиться могут все желающие.")
    elif message.text == "💎 Дабл — инструкция":
        bot.send_message(message.chat.id, "💎 <b>Правила Дабла</b>\nКоманда: <code>дбл [сумма] [x2/x3/x5]</code>\nВыпадает один множитель. Угадал — получаешь ставку * множитель.\nДлится 30 секунд.")
    elif message.text == "🎲 Кости (мультиплеер) — инструкция":
        bot.send_message(message.chat.id, "🎲 <b>Правила Костей</b>\nСоздать игру: <code>кости [сумма] [количество игроков]</code>\nПрисоединиться: <code>кости присоединиться [сумма]</code>\nПобеждает тот, кто выбросил наибольшее число, и забирает банк.")
    elif message.text == "🎰 Слоты — инструкция":
        bot.send_message(message.chat.id, "🎰 <b>Слоты</b>\nКоманда: <code>/слоты [сумма]</code>\nВыигрыш: 2x при двух одинаковых, 10x при трёх.")
    elif message.text == "✊ КНБ — инструкция":
        bot.send_message(message.chat.id, "✊ <b>Камень, ножницы, бумага</b>\nКоманда: <code>/кнб [камень/ножницы/бумага] [сумма]</code>\nВыигрыш: x2 от ставки.")
    elif message.text == "🔢 Угадай — инструкция":
        bot.send_message(message.chat.id, "🔢 <b>Угадай число</b>\nКоманда: <code>/угадай [1-10] [сумма]</code>\nВыигрыш: x5 от ставки.")
    bot.send_message(message.chat.id, "⬅️ Используйте кнопку 'Назад', чтобы вернуться.")

@bot.message_handler(func=lambda m: m.text == "🔙 Назад")
def back_to_main(message):
    user_id = message.from_user.id
    bot.send_message(message.chat.id, "Главное меню:", reply_markup=main_menu(user_id))

# ==================== ГРУППОВЫЕ ИГРЫ ====================
@bot.message_handler(func=lambda m: m.chat.type in ['group', 'supergroup'] and m.text.lower().startswith("кости "))
@not_banned
@not_muted
def dice_group_command(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    parts = message.text.split()
    if len(parts) == 3 and parts[1].isdigit() and parts[2].isdigit():
        bet = int(parts[1])
        required = int(parts[2])
        if bet < 1 or required < 2 or required > 10:
            bot.send_message(chat_id, "❌ Ставка от 1 LS, количество игроков от 2 до 10.")
            return
        if chat_id in active_dice_games:
            bot.send_message(chat_id, "❌ В этом чате уже идёт игра в кости. Дождитесь окончания.")
            return
        user = get_user(user_id)
        if user['balance_ls'] < bet:
            bot.send_message(chat_id, "❌ Недостаточно LS.")
            return
        user['balance_ls'] -= bet
        active_dice_games[chat_id] = {
            'required_players': required,
            'players': {user_id: {'bet': bet}},
            'bank': bet,
            'creator': user_id,
            'status': 'waiting'
        }
        save_db()
        bot.send_message(chat_id, f"🎲 Игра в кости создана! Ставка {format_number(bet)} LS. Нужно ещё {required-1} игроков. Присоединяйтесь: <code>кости присоединиться {bet}</code>")
    elif len(parts) >= 3 and parts[1] == "присоединиться" and parts[2].isdigit():
        if chat_id not in active_dice_games:
            bot.send_message(chat_id, "❌ Нет активной игры. Создайте: <code>кости [сумма] [количество]</code>")
            return
        game = active_dice_games[chat_id]
        if game['status'] != 'waiting':
            bot.send_message(chat_id, "❌ Игра уже началась.")
            return
        bet = int(parts[2])
        if bet != game['players'][game['creator']]['bet']:
            bot.send_message(chat_id, f"❌ Ставка должна быть {format_number(game['players'][game['creator']]['bet'])} LS.")
            return
        if user_id in game['players']:
            bot.send_message(chat_id, "❌ Вы уже в игре.")
            return
        user = get_user(user_id)
        if user['balance_ls'] < bet:
            bot.send_message(chat_id, "❌ Недостаточно LS.")
            return
        user['balance_ls'] -= bet
        game['players'][user_id] = {'bet': bet}
        save_db()
        bot.send_message(chat_id, f"✅ <a href='tg://user?id={user_id}'>id{user_id}</a> присоединился! ({len(game['players'])}/{game['required_players']})")
        if len(game['players']) == game['required_players']:
            start_dice_game(chat_id)
    else:
        bot.send_message(chat_id, "❌ Используйте: <code>кости [сумма] [количество]</code> или <code>кости присоединиться [сумма]</code>")

@bot.message_handler(func=lambda m: m.chat.type in ['group', 'supergroup'] and m.text.lower().startswith("р "))
@not_banned
@not_muted
def roulette_group_command(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    parts = message.text.split()
    if len(parts) != 3:
        bot.send_message(chat_id, "❌ Формат: <code>р [сумма] [число]</code>")
        return
    try:
        bet = int(parts[1])
        number = int(parts[2])
    except:
        bot.send_message(chat_id, "❌ Неверные числа.")
        return
    if bet < 1 or number < 1 or number > 36:
        bot.send_message(chat_id, "❌ Ставка от 1 LS, число от 1 до 36.")
        return
    user = get_user(user_id)
    if user['balance_ls'] < bet:
        bot.send_message(chat_id, "❌ Недостаточно LS.")
        return
    if chat_id not in active_roulettes:
        user['balance_ls'] -= bet
        save_db()
        timer = threading.Timer(60.0, finish_roulette, args=[chat_id])
        timer.start()
        active_roulettes[chat_id] = {
            'players': {user_id: {'bet': bet, 'number': number}},
            'end_time': now_moscow() + timedelta(seconds=60),
            'timer': timer
        }
        bot.send_message(chat_id, f"🎰 Рулетка начата! Приём ставок 60 секунд. Ставка {format_number(bet)} LS на число {number}.\nПрисоединяйтесь: <code>р [сумма] [число]</code>")
    else:
        game = active_roulettes[chat_id]
        user['balance_ls'] -= bet
        game['players'][user_id] = {'bet': bet, 'number': number}
        save_db()
        bot.send_message(chat_id, f"✅ <a href='tg://user?id={user_id}'>id{user_id}</a> поставил {format_number(bet)} LS на число {number}")

@bot.message_handler(func=lambda m: m.chat.type in ['group', 'supergroup'] and m.text.lower().startswith("дбл "))
@not_banned
@not_muted
def double_group_command(message):
    chat_id = message.chat.id
    user_id = message.from_user.id
    parts = message.text.split()
    if len(parts) != 3:
        bot.send_message(chat_id, "❌ Формат: <code>дбл [сумма] [x2/x3/x5]</code>")
        return
    try:
        bet = int(parts[1])
        choice = parts[2].lower()
    except:
        bot.send_message(chat_id, "❌ Неверные данные.")
        return
    if bet < 1 or choice not in ['x2','x3','x5']:
        bot.send_message(chat_id, "❌ Ставка от 1 LS, выбор: x2, x3 или x5.")
        return
    user = get_user(user_id)
    if user['balance_ls'] < bet:
        bot.send_message(chat_id, "❌ Недостаточно LS.")
        return
    if chat_id not in active_doubles:
        user['balance_ls'] -= bet
        save_db()
        timer = threading.Timer(30.0, finish_double, args=[chat_id])
        timer.start()
        active_doubles[chat_id] = {
            'players': {user_id: {'bet': bet, 'choice': choice}},
            'end_time': now_moscow() + timedelta(seconds=30),
            'timer': timer
        }
        bot.send_message(chat_id, f"💎 Дабл начат! Приём ставок 30 секунд. Ставка {format_number(bet)} LS на {choice}.\nПрисоединяйтесь: <code>дбл [сумма] [x2/x3/x5]</code>")
    else:
        game = active_doubles[chat_id]
        user['balance_ls'] -= bet
        game['players'][user_id] = {'bet': bet, 'choice': choice}
        save_db()
        bot.send_message(chat_id, f"✅ <a href='tg://user?id={user_id}'>id{user_id}</a> поставил {format_number(bet)} LS на {choice}")

# ==================== НОВЫЕ ИГРЫ (СЛОТЫ, КНБ, УГАДАЙ) ====================
@bot.message_handler(commands=['слоты'])
@not_banned
@not_muted
def slots(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    parts = message.text.split()
    if len(parts) != 2:
        bot.reply_to(message, "❌ Формат: /слоты [сумма]")
        return
    try:
        bet = int(parts[1])
    except:
        bot.reply_to(message, "❌ Сумма должна быть числом.")
        return
    if bet < 100:
        bot.reply_to(message, "❌ Минимальная ставка 100 LS.")
        return
    if user['balance_ls'] < bet:
        bot.reply_to(message, "❌ Недостаточно LS.")
        return
    user['balance_ls'] -= bet
    reel = ['🍒', '🍋', '🍊', '🍉', '⭐', '💎']
    result = [random.choice(reel) for _ in range(3)]
    line = " | ".join(result)
    win = 0
    if result[0] == result[1] == result[2]:
        win = bet * 10
    elif result[0] == result[1] or result[1] == result[2] or result[0] == result[2]:
        win = bet * 2
    if win > 0:
        user['balance_ls'] += win
        add_xp(user_id, 5)
        add_game_played(user_id)
        bot.reply_to(message, f"🎰 <b>СЛОТЫ</b>\n{line}\n✅ ВЫИГРЫШ: +{format_number(win)} LS!")
    else:
        add_game_played(user_id)
        bot.reply_to(message, f"🎰 <b>СЛОТЫ</b>\n{line}\n❌ ПРОИГРЫШ: -{format_number(bet)} LS")
    save_db()

@bot.message_handler(commands=['кнб'])
@not_banned
@not_muted
def rps_command(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    parts = message.text.split()
    if len(parts) != 3:
        bot.reply_to(message, "❌ Формат: /кнб [камень/ножницы/бумага] [сумма]")
        return
    choice = parts[1].lower()
    if choice not in ['камень', 'ножницы', 'бумага']:
        bot.reply_to(message, "❌ Выберите: камень, ножницы или бумага.")
        return
    try:
        bet = int(parts[2])
    except:
        bot.reply_to(message, "❌ Сумма должна быть числом.")
        return
    if bet < 50:
        bot.reply_to(message, "❌ Минимальная ставка 50 LS.")
        return
    if user['balance_ls'] < bet:
        bot.reply_to(message, "❌ Недостаточно LS.")
        return
    user['balance_ls'] -= bet
    bot_choice = random.choice(['камень', 'ножницы', 'бумага'])
    win = False
    if (choice == 'камень' and bot_choice == 'ножницы') or \
       (choice == 'ножницы' and bot_choice == 'бумага') or \
       (choice == 'бумага' and bot_choice == 'камень'):
        win = True
    if win:
        win_amount = bet * 2
        user['balance_ls'] += win_amount
        add_xp(user_id, 5)
        add_game_played(user_id)
        bot.reply_to(message, f"✊📄✂️ <b>КНБ</b>\nВаш выбор: {choice}\nВыбор бота: {bot_choice}\n✅ ВЫ ВЫИГРАЛИ +{format_number(win_amount)} LS!")
    else:
        add_game_played(user_id)
        bot.reply_to(message, f"✊📄✂️ <b>КНБ</b>\nВаш выбор: {choice}\nВыбор бота: {bot_choice}\n❌ ВЫ ПРОИГРАЛИ -{format_number(bet)} LS")
    save_db()

@bot.message_handler(commands=['угадай'])
@not_banned
@not_muted
def guess_command(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    parts = message.text.split()
    if len(parts) != 3:
        bot.reply_to(message, "❌ Формат: /угадай [число от 1 до 10] [сумма]")
        return
    try:
        guess = int(parts[1])
        bet = int(parts[2])
    except:
        bot.reply_to(message, "❌ Число и сумма должны быть числами.")
        return
    if guess < 1 or guess > 10:
        bot.reply_to(message, "❌ Число от 1 до 10.")
        return
    if bet < 100:
        bot.reply_to(message, "❌ Минимальная ставка 100 LS.")
        return
    if user['balance_ls'] < bet:
        bot.reply_to(message, "❌ Недостаточно LS.")
        return
    user['balance_ls'] -= bet
    secret = random.randint(1, 10)
    if guess == secret:
        win = bet * 5
        user['balance_ls'] += win
        add_xp(user_id, 5)
        add_game_played(user_id)
        bot.reply_to(message, f"🔢 <b>УГАДАЙ ЧИСЛО</b>\nЗагадано: {secret}\nВы угадали! +{format_number(win)} LS")
    else:
        add_game_played(user_id)
        bot.reply_to(message, f"🔢 <b>УГАДАЙ ЧИСЛО</b>\nЗагадано: {secret}\nВы не угадали. -{format_number(bet)} LS")
    save_db()

# ==================== ТОПЫ ====================
@bot.message_handler(commands=['топ'])
def top_ls(message):
    all_users = [(uid, data['balance_ls']) for uid, data in users.items()]
    sorted_users = sorted(all_users, key=lambda x: x[1], reverse=True)[:10]
    text = "<b>🏆 ТОП-10 БОГАТЫХ ИГРОКОВ (LS)</b>\n\n"
    for i, (uid, bal) in enumerate(sorted_users, 1):
        text += f"{i}. <a href='tg://user?id={uid}'>id{uid}</a> — <b>{format_number(bal)}</b> LS\n"
    bot.send_message(message.chat.id, text)

@bot.message_handler(commands=['топ обф'])
def top_obf(message):
    all_users = [(uid, data['balance_obf']) for uid, data in users.items()]
    sorted_users = sorted(all_users, key=lambda x: x[1], reverse=True)[:5]
    text = "<b>🏆 ТОП-5 ПО ОБФ</b>\n\n"
    for i, (uid, bal) in enumerate(sorted_users, 1):
        text += f"{i}. <a href='tg://user?id={uid}'>id{uid}</a> — <b>{bal}</b> ОБФ\n"
    bot.send_message(message.chat.id, text)

# ==================== ПЕРЕДАЧА ВАЛЮТЫ ====================
@bot.message_handler(commands=['дать'])
@not_banned
def give_ls(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    try:
        parts = message.text.split()
        amount = int(parts[1])
        if not message.reply_to_message:
            bot.send_message(message.chat.id, "❌ Ответьте на сообщение получателя")
            return
        target_id = message.reply_to_message.from_user.id
        if target_id == user_id:
            bot.send_message(message.chat.id, "❌ Нельзя перевести самому себе")
            return
        if amount <= 0 or user['balance_ls'] < amount:
            bot.send_message(message.chat.id, "❌ Недостаточно LS или сумма неверна")
            return
        target = get_user(target_id)
        user['balance_ls'] -= amount
        target['balance_ls'] += amount
        update_quest_progress(user_id, "transfer", amount)
        save_db()
        bot.send_message(message.chat.id, f"✅ Переведено <b>{format_number(amount)} LS</b> пользователю <a href='tg://user?id={target_id}'>id{target_id}</a>")
        bot.send_message(target_id, f"💰 Вам перевели <b>{format_number(amount)} LS</b> от <a href='tg://user?id={user_id}'>id{user_id}</a>")
    except:
        bot.send_message(message.chat.id, "❌ Используйте: <code>дать [сумма]</code> в ответ на сообщение получателя")

@bot.message_handler(commands=['перевод'])
@not_banned
def give_obf(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    try:
        parts = message.text.split()
        amount = int(parts[1])
        if not message.reply_to_message:
            bot.send_message(message.chat.id, "❌ Ответьте на сообщение получателя")
            return
        target_id = message.reply_to_message.from_user.id
        if target_id == user_id:
            bot.send_message(message.chat.id, "❌ Нельзя самому себе")
            return
        if amount <= 0 or user['balance_obf'] < amount:
            bot.send_message(message.chat.id, "❌ Недостаточно ОБФ")
            return
        target = get_user(target_id)
        user['balance_obf'] -= amount
        target['balance_obf'] += amount
        save_db()
        bot.send_message(message.chat.id, f"✅ Переведено <b>{amount} ОБФ</b> пользователю <a href='tg://user?id={target_id}'>id{target_id}</a>")
        bot.send_message(target_id, f"🎁 Вам перевели <b>{amount} ОБФ</b> от <a href='tg://user?id={user_id}'>id{user_id}</a>")
    except:
        bot.send_message(message.chat.id, "❌ Используйте: <code>перевод [сумма]</code> в ответ на сообщение")

# ==================== АВТОСАЛОН И МАШИНЫ ====================
CARS = {
    "Lada Granta": 1_000_000,
    "Hyundai Solaris": 2_500_000,
    "Toyota Camry": 5_000_000,
    "BMW X5": 15_000_000,
    "Mercedes S-Class": 30_000_000,
    "Porsche 911": 50_000_000
}

@bot.message_handler(func=lambda m: m.text == "🏎️ Автосалон")
def show_auto_salon(message):
    text = "<b>🏎️ АВТОСАЛОН</b>\n\n"
    for name, price in CARS.items():
        text += f"• <b>{name}</b> — {format_number(price)} LS\n"
    text += "\nКупить: <code>купить [название]</code>\nАренда: <code>аренда [название] [дни]</code> (стоимость аренды = цена/100 * дни)"
    bot.send_message(message.chat.id, text)

@bot.message_handler(func=lambda m: m.text.lower().startswith("купить "))
@not_banned
def buy_car(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    car_name = message.text[7:].strip()
    found = None
    for name in CARS:
        if name.lower() == car_name.lower():
            found = name
            break
    if not found:
        bot.send_message(message.chat.id, "❌ Машина не найдена. Список: " + ", ".join(CARS.keys()))
        return
    price = CARS[found]
    if user['balance_ls'] < price:
        bot.send_message(message.chat.id, f"❌ Недостаточно LS. Нужно {format_number(price)} LS")
        return
    if user.get('car'):
        bot.send_message(message.chat.id, "❌ У вас уже есть машина. Продажа пока не доступна.")
        return
    user['balance_ls'] -= price
    user['car'] = {"name": found, "price": price, "plate": None}
    if 'car_plates' not in user:
        user['car_plates'] = []
    save_db()
    bot.send_message(message.chat.id, f"✅ Вы купили <b>{found}</b> за {format_number(price)} LS!\nИспользуйте <code>таксовать</code> для заработка и <code>моя машина</code> для номера.")
    check_achievements(user_id)

@bot.message_handler(commands=['моя машина'])
@not_banned
def my_car(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    if not user.get('car') and not user.get('rental_car'):
        bot.send_message(message.chat.id, "❌ У вас нет машины. Купите или арендуйте.")
        return
    keyboard = InlineKeyboardMarkup()
    if user.get('car'):
        keyboard.add(InlineKeyboardButton("🎲 Выбить номер", callback_data="new_plate"))
        keyboard.add(InlineKeyboardButton("🔄 Сменить номер", callback_data="change_plate"))
    if user.get('car'):
        plate = user['car'].get('plate', 'Нет номера')
        text = f"🚗 <b>Ваша машина:</b> {user['car']['name']}\n💰 Цена: {format_number(user['car']['price'])} LS\n🔢 Номер: {plate}\n"
    else:
        expires = user['rental_car']['expires'][:10]
        text = f"🚗 <b>Арендовано:</b> {user['rental_car']['name']}\n⏳ Действует до: {expires}\n"
    bot.send_message(message.chat.id, text, reply_markup=keyboard)

@bot.callback_query_handler(func=lambda call: call.data == "new_plate")
def generate_plate(call):
    user_id = call.from_user.id
    user = get_user(user_id)
    if not user.get('car'):
        bot.answer_callback_query(call.id, "У вас нет собственной машины")
        return
    cost = 10000
    if user['balance_ls'] < cost:
        bot.answer_callback_query(call.id, f"Недостаточно LS. Нужно {format_number(cost)} LS")
        return
    letters = ''.join(random.choices('АВЕКМНОРСТУХ', k=3))
    digits = f"{random.randint(1,999):03d}"
    plate = f"{letters} {digits}"
    user['balance_ls'] -= cost
    user['car']['plate'] = plate
    if plate not in user.get('car_plates', []):
        user.setdefault('car_plates', []).append(plate)
    save_db()
    bot.edit_message_text(f"🔢 Новый номер: <b>{plate}</b> (списано {format_number(cost)} LS)", call.message.chat.id, call.message.message_id)
    bot.answer_callback_query(call.id)

@bot.callback_query_handler(func=lambda call: call.data == "change_plate")
def change_plate(call):
    user_id = call.from_user.id
    user = get_user(user_id)
    plates = user.get('car_plates', [])
    if not plates:
        bot.answer_callback_query(call.id, "Нет других номеров. Используйте 'Выбить номер'")
        return
    keyboard = InlineKeyboardMarkup()
    for plate in plates:
        keyboard.add(InlineKeyboardButton(plate, callback_data=f"select_plate_{plate}"))
    bot.edit_message_text("Выберите номер из коллекции:", call.message.chat.id, call.message.message_id, reply_markup=keyboard)

@bot.callback_query_handler(func=lambda call: call.data.startswith("select_plate_"))
def select_plate(call):
    user_id = call.from_user.id
    user = get_user(user_id)
    plate = call.data[13:]
    if user.get('car'):
        user['car']['plate'] = plate
        save_db()
        bot.answer_callback_query(call.id, f"Номер {plate} установлен")
        bot.edit_message_text(f"✅ Текущий номер изменён на {plate}", call.message.chat.id, call.message.message_id)
    else:
        bot.answer_callback_query(call.id, "Нет машины")

@bot.message_handler(commands=['таксовать'])
@not_banned
def taxi(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    car = user.get('car') or user.get('rental_car')
    if not car:
        bot.send_message(message.chat.id, "❌ Нет машины. Купите или арендуйте.")
        return
    last_taxi = user.get('taxi_cooldown')
    if last_taxi:
        try:
            last = datetime.fromisoformat(last_taxi)
            if now_moscow() - last < timedelta(minutes=3):
                remain = int((timedelta(minutes=3) - (now_moscow() - last)).total_seconds() // 60)
                bot.send_message(message.chat.id, f"❌ Подождите {remain+1} минут перед следующей поездкой.")
                return
        except:
            pass
    price = car['price']
    if price >= 50_000_000:
        min_earn, max_earn = 50000, 100000
    elif price >= 30_000_000:
        min_earn, max_earn = 40000, 80000
    elif price >= 15_000_000:
        min_earn, max_earn = 30000, 60000
    elif price >= 5_000_000:
        min_earn, max_earn = 20000, 40000
    elif price >= 1_000_000:
        min_earn, max_earn = 10000, 20000
    else:
        min_earn, max_earn = 5000, 10000
    earn = random.randint(min_earn, max_earn)
    user['balance_ls'] += earn
    user['taxi_cooldown'] = now_moscow().isoformat()
    save_db()
    bot.send_message(message.chat.id, f"🚖 Таксование: +{format_number(earn)} LS!")
    update_quest_progress(user_id, "earn", earn)

@bot.message_handler(commands=['аренда'])
@not_banned
def rent_car(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    try:
        parts = message.text.split()
        car_name = parts[1]
        days = int(parts[2])
    except:
        bot.send_message(message.chat.id, "❌ Формат: <code>аренда [название] [дни]</code>\nПример: аренда \"Toyota Camry\" 3")
        return
    found = None
    for name in CARS:
        if name.lower() == car_name.lower():
            found = name
            break
    if not found:
        bot.send_message(message.chat.id, "❌ Машина не найдена.")
        return
    if days < 1 or days > 30:
        bot.send_message(message.chat.id, "❌ Дни от 1 до 30")
        return
    price_per_day = CARS[found] // 100
    total = price_per_day * days
    if user['balance_ls'] < total:
        bot.send_message(message.chat.id, f"❌ Нужно {format_number(total)} LS")
        return
    if user.get('rental_car') or user.get('car'):
        bot.send_message(message.chat.id, "❌ У вас уже есть машина или аренда. Продайте или дождитесь окончания.")
        return
    user['balance_ls'] -= total
    user['rental_car'] = {
        "name": found,
        "price": CARS[found],
        "expires": (now_moscow() + timedelta(days=days)).isoformat()
    }
    save_db()
    bot.send_message(message.chat.id, f"✅ Арендована <b>{found}</b> на {days} дней. Теперь можно таксовать.")

# ==================== БАНК ====================
@bot.message_handler(func=lambda m: m.text == "🏦 Банк")
def bank_help(message):
    bot.send_message(message.chat.id, "🏦 <b>БАНК</b>\nПоложить под процент: <code>банк положить [сумма] [дни]</code>\nПроцент 5% в день (сложный). По истечении срока вы получите сумму + проценты.\nПример: <code>банк положить 10000 7</code>")

@bot.message_handler(func=lambda m: m.text.lower().startswith("банк положить"))
@not_banned
def bank_deposit(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    try:
        parts = message.text.split()
        amount = int(parts[2])
        days = int(parts[3])
    except:
        bot.send_message(message.chat.id, "❌ Формат: <code>банк положить [сумма] [дни]</code>")
        return
    if amount < 1000 or days < 1 or days > 365:
        bot.send_message(message.chat.id, "❌ Сумма от 1000 LS, дни от 1 до 365")
        return
    if user['balance_ls'] < amount:
        bot.send_message(message.chat.id, "❌ Недостаточно LS")
        return
    if user['bank_deposit']['amount'] > 0:
        bot.send_message(message.chat.id, "❌ У вас уже есть активный депозит. Дождитесь окончания.")
        return
    user['balance_ls'] -= amount
    user['bank_deposit'] = {
        "amount": amount,
        "days_left": days,
        "start_date": now_moscow().isoformat(),
        "percent": 5,
        "last_update": now_moscow().isoformat()
    }
    save_db()
    bot.send_message(message.chat.id, f"✅ Депозит {format_number(amount)} LS под 5% на {days} дней.")

# ==================== ФОНОВЫЕ ЗАДАЧИ ====================
def background_worker():
    while True:
        now = now_moscow()
        for uid, u in list(users.items()):
            # Депозиты
            dep = u.get('bank_deposit')
            if dep and dep['amount'] > 0 and dep['days_left'] > 0:
                last_update = dep.get('last_update')
                if last_update:
                    try:
                        last = datetime.fromisoformat(last_update)
                        days_passed = (now - last).days
                    except:
                        days_passed = 0
                else:
                    days_passed = 0
                    dep['last_update'] = now.isoformat()
                if days_passed > 0:
                    days_to_process = min(days_passed, dep['days_left'])
                    for _ in range(days_to_process):
                        interest = int(dep['amount'] * dep['percent'] / 100)
                        dep['amount'] += interest
                    dep['days_left'] = max(0, dep['days_left'] - days_passed)
                    dep['last_update'] = now.isoformat()
                    if dep['days_left'] <= 0:
                        u['balance_ls'] += dep['amount']
                        try:
                            bot.send_message(int(uid), f"🏦 Депозит завершён! Получено {format_number(dep['amount'])} LS")
                        except:
                            pass
                        dep['amount'] = 0
                        dep['days_left'] = 0
                    save_db()
            # Аренда
            rent = u.get('rental_car')
            if rent and 'expires' in rent:
                try:
                    if now > datetime.fromisoformat(rent['expires']):
                        u['rental_car'] = None
                        save_db()
                        try:
                            bot.send_message(int(uid), "🚗 Срок аренды истёк. Машина возвращена.")
                        except:
                            pass
                except:
                    pass
            # Ежедневные задания сброс
            quest = u.get('daily_quests')
            if quest and quest.get('date'):
                try:
                    if datetime.fromisoformat(quest['date']).date() != now.date():
                        u['daily_quests'] = {"date": None, "completed": False, "reward_taken": False}
                        save_db()
                except:
                    pass
        time.sleep(30)

threading.Thread(target=background_worker, daemon=True).start()

# ==================== КОНТЕЙНЕР ====================
@bot.message_handler(func=lambda m: m.text == "🎁 Контейнер")
@not_banned
def container(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    now = now_moscow()
    if not (now.hour == 15 and 0 <= now.minute <= 15):
        bot.send_message(message.chat.id, "⏳ Контейнеры доступны только с <b>15:00 до 15:15</b> МСК ежедневно.")
        return
    container_date = user.get('container_date')
    if user.get('container_claimed') and container_date:
        try:
            if now.date() == datetime.fromisoformat(container_date).date():
                bot.send_message(message.chat.id, "❌ Сегодня контейнер уже получен. Ждите завтра.")
                return
        except:
            pass
    prize_type = random.choice(["ls", "obf", "vip_day"])
    if prize_type == "ls":
        amount = random.randint(100_000, 750_000)
        user['balance_ls'] += amount
        bot.send_message(message.chat.id, f"🎁 Контейнер: +{format_number(amount)} LS")
        update_quest_progress(user_id, "earn", amount)
    elif prize_type == "obf":
        amount = random.randint(100, 1000)
        user['balance_obf'] += amount
        bot.send_message(message.chat.id, f"🎁 Контейнер: +{amount} ОБФ")
    else:
        user['vip'] = "Silver"
        user['vip_until'] = (now + timedelta(days=1)).isoformat()
        bot.send_message(message.chat.id, "🎁 Контейнер: +1 день VIP Silver!")
    user['container_claimed'] = True
    user['container_date'] = now.isoformat()
    save_db()

# ==================== ПРОМОКОДЫ ====================
try:
    with open('promocodes.json', 'r', encoding='utf-8') as f:
        promocodes = json.load(f)
except:
    promocodes = {}

@bot.message_handler(commands=['промик'])
def create_promo(message):
    user_id = message.from_user.id
    if not get_user(user_id).get('admin', False):
        bot.send_message(message.chat.id, "⛔ Только админ")
        return
    try:
        parts = message.text.split()
        amount = int(parts[1])
        uses = int(parts[2])
        name = parts[3]
    except:
        bot.send_message(message.chat.id, "❌ /промик [сумма] [кол-во] [название]")
        return
    code = name.upper()
    promocodes[code] = {"amount": amount, "uses_left": uses}
    with open('promocodes.json', 'w', encoding='utf-8') as f:
        json.dump(promocodes, f, indent=4, ensure_ascii=False)
    bot.send_message(message.chat.id, f"✅ Промокод {code} на {amount} LS, активаций: {uses}")

@bot.message_handler(commands=['промо'])
@bot.message_handler(func=lambda m: m.text.lower().startswith("промо "))
@not_banned
def use_promo_logic(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    try:
        if message.text.startswith('/'):
            code = message.text.split()[1].upper()
        else:
            code = message.text.split()[1].upper()
    except:
        bot.send_message(message.chat.id, "❌ Используйте: <code>промо [код]</code>")
        return
    if code not in promocodes:
        bot.send_message(message.chat.id, "❌ Неверный промокод")
        return
    promo = promocodes[code]
    if promo['uses_left'] <= 0:
        bot.send_message(message.chat.id, "❌ Промокод использован")
        return
    user['balance_ls'] += promo['amount']
    promo['uses_left'] -= 1
    if promo['uses_left'] == 0:
        del promocodes[code]
    with open('promocodes.json', 'w', encoding='utf-8') as f:
        json.dump(promocodes, f, indent=4, ensure_ascii=False)
    save_db()
    bot.send_message(message.chat.id, f"✅ +{format_number(promo['amount'])} LS")
    update_quest_progress(user_id, "earn", promo['amount'])

# ==================== ДОНАТ / VIP ====================
@bot.message_handler(func=lambda m: m.text == "🛒 Донат")
def donate_menu_handler(message):
    bot.send_message(message.chat.id, "🛒 <b>ДОНАТ-МЕНЮ</b>", reply_markup=donate_menu())

@bot.message_handler(func=lambda m: m.text == "💎 VIP STATUS")
def vip_menu(message):
    keyboard = InlineKeyboardMarkup(row_width=1)
    keyboard.add(InlineKeyboardButton("🥈 Silver (1 день) - 150 ОБФ", callback_data="vip_silver"))
    keyboard.add(InlineKeyboardButton("🥇 Gold (7 дней) - 500 ОБФ", callback_data="vip_gold"))
    keyboard.add(InlineKeyboardButton("👑 Premium (30 дней) - 1500 ОБФ", callback_data="vip_premium"))
    bot.send_message(message.chat.id, "💎 <b>ВЫБЕРИ VIP-СТАТУС</b>", reply_markup=keyboard)

@bot.message_handler(func=lambda m: m.text == "💎 VIP-Привилегии")
@not_banned
def vip_privileges(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    check_vip_expired(user_id)
    if user['vip'] == "Нет":
        bot.send_message(message.chat.id, "У вас нет VIP. Купите в донат-меню.")
        return
    until = user.get('vip_until', 'неизвестно')
    try:
        date_str = datetime.fromisoformat(until).strftime("%d.%m.%Y %H:%M")
    except:
        date_str = until
    text = f"💎 Ваш VIP: {user['vip']}\n⏳ Действует до: {date_str}\n\nПреимущества: +% к выигрышам в играх."
    bot.send_message(message.chat.id, text)

@bot.callback_query_handler(func=lambda call: call.data.startswith("vip_"))
def buy_vip(call):
    user_id = call.from_user.id
    user = get_user(user_id)
    level = call.data.split("_")[1]
    costs = {"silver": 150, "gold": 500, "premium": 1500}
    days = {"silver": 1, "gold": 7, "premium": 30}
    if user['balance_obf'] < costs[level]:
        bot.answer_callback_query(call.id, "Недостаточно ОБФ")
        return
    user['balance_obf'] -= costs[level]
    user['vip'] = level.capitalize()
    user['vip_until'] = (now_moscow() + timedelta(days=days[level])).isoformat()
    save_db()
    bot.answer_callback_query(call.id, f"VIP {level.capitalize()} куплен!")
    bot.send_message(call.message.chat.id, f"✅ VIP {level.capitalize()} на {days[level]} дней!")
    check_achievements(user_id)

# ==================== АДМИН-ПАНЕЛЬ ====================
@bot.message_handler(commands=['admin'])
def admin_panel(message):
    user_id = message.from_user.id
    if message.text == f"/admin {ADMIN_PASSWORD}":
        user = get_user(user_id)
        user['admin'] = True
        save_db()
        keyboard = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
        keyboard.add(KeyboardButton('💰 Выдать LS'), KeyboardButton('💸 Забрать LS'))
        keyboard.add(KeyboardButton('🎁 Выдать ОБФ'), KeyboardButton('🚫 Разбан'))
        keyboard.add(KeyboardButton('🔇 Мут'), KeyboardButton('🔨 Бан'))
        keyboard.add(KeyboardButton('🏷️ Создать промокод'))
        bot.send_message(message.chat.id, "✅ Админ-панель активирована", reply_markup=keyboard)
        log_admin_action(user_id, "Вход в админ-панель")
    else:
        bot.send_message(message.chat.id, "⛔ Неверный пароль.")

@bot.message_handler(func=lambda m: m.text in ["💰 Выдать LS", "💸 Забрать LS", "🎁 Выдать ОБФ", "🔇 Мут", "🔨 Бан", "🚫 Разбан", "🏷️ Создать промокод"])
def admin_actions_buttons(message):
    user_id = message.from_user.id
    if not get_user(user_id).get('admin', False):
        return
    if message.text == "💰 Выдать LS":
        bot.send_message(message.chat.id, "Ответьте на сообщение пользователя и напишите: <code>выдать ls [сумма]</code>")
    elif message.text == "💸 Забрать LS":
        bot.send_message(message.chat.id, "Ответьте: <code>забрать ls [сумма]</code>")
    elif message.text == "🎁 Выдать ОБФ":
        bot.send_message(message.chat.id, "Ответьте: <code>выдать обф [сумма]</code>")
    elif message.text == "🔇 Мут":
        bot.send_message(message.chat.id, "Ответьте: <code>мут</code>")
    elif message.text == "🔨 Бан":
        bot.send_message(message.chat.id, "Ответьте: <code>бан</code>")
    elif message.text == "🚫 Разбан":
        bot.send_message(message.chat.id, "Ответьте: <code>разбан</code>")
    elif message.text == "🏷️ Создать промокод":
        bot.send_message(message.chat.id, "Используйте: <code>/промик [сумма] [кол-во] [название]</code>")

@bot.message_handler(func=lambda m: m.reply_to_message and m.text.lower().startswith(("выдать ls", "забрать ls", "выдать обф", "мут", "бан", "разбан")))
def exec_admin(message):
    admin_id = message.from_user.id
    if not get_user(admin_id).get('admin', False):
        return
    target_id = message.reply_to_message.from_user.id
    target = get_user(target_id)
    cmd = message.text.lower().split()
    try:
        if cmd[0] == "выдать" and cmd[1] == "ls":
            amount = int(cmd[2])
            target['balance_ls'] += amount
            save_db()
            bot.send_message(message.chat.id, f"✅ Выдано {format_number(amount)} LS id{target_id}")
            log_admin_action(admin_id, "выдать LS", target_id, str(amount))
        elif cmd[0] == "забрать" and cmd[1] == "ls":
            amount = int(cmd[2])
            target['balance_ls'] = max(0, target['balance_ls'] - amount)
            save_db()
            bot.send_message(message.chat.id, f"✅ Забрано {format_number(amount)} LS у id{target_id}")
            log_admin_action(admin_id, "забрать LS", target_id, str(amount))
        elif cmd[0] == "выдать" and cmd[1] == "обф":
            amount = int(cmd[2])
            target['balance_obf'] += amount
            save_db()
            bot.send_message(message.chat.id, f"✅ Выдано {amount} ОБФ id{target_id}")
            log_admin_action(admin_id, "выдать ОБФ", target_id, str(amount))
        elif cmd[0] == "мут":
            target['muted'] = True
            save_db()
            bot.send_message(message.chat.id, f"🔇 Игрок id{target_id} замьючен")
            log_admin_action(admin_id, "мут", target_id)
        elif cmd[0] == "бан":
            target['banned'] = True
            save_db()
            bot.send_message(message.chat.id, f"🔨 Игрок id{target_id} забанен")
            log_admin_action(admin_id, "бан", target_id)
        elif cmd[0] == "разбан":
            target['banned'] = False
            save_db()
            bot.send_message(message.chat.id, f"✅ Игрок id{target_id} разбанен")
            log_admin_action(admin_id, "разбан", target_id)
    except Exception as e:
        bot.send_message(message.chat.id, f"❌ Ошибка: {e}")

# ==================== ДОСТИЖЕНИЯ ====================
ACHIEVEMENTS = {
    "millionaire": {"name": "Миллионер", "desc": "Накопить 1 000 000 LS", "reward": 100000},
    "racer": {"name": "Гонщик", "desc": "Купить любую машину", "reward": 50000},
    "gambler": {"name": "Азартный", "desc": "Сыграть 10 игр", "reward": 75000},
    "vip_member": {"name": "VIP", "desc": "Купить любой VIP-статус", "reward": 200},
}

def check_achievements(user_id):
    user = get_user(user_id)
    new = []
    if user['balance_ls'] >= 1_000_000 and "millionaire" not in user['achievements']:
        user['achievements'].append("millionaire")
        user['balance_ls'] += ACHIEVEMENTS["millionaire"]["reward"]
        new.append(ACHIEVEMENTS["millionaire"]["name"])
    if user.get('car') and "racer" not in user['achievements']:
        user['achievements'].append("racer")
        user['balance_ls'] += ACHIEVEMENTS["racer"]["reward"]
        new.append(ACHIEVEMENTS["racer"]["name"])
    if user['games_played'] >= 10 and "gambler" not in user['achievements']:
        user['achievements'].append("gambler")
        user['balance_ls'] += ACHIEVEMENTS["gambler"]["reward"]
        new.append(ACHIEVEMENTS["gambler"]["name"])
    if user['vip'] != "Нет" and "vip_member" not in user['achievements']:
        user['achievements'].append("vip_member")
        user['balance_obf'] += ACHIEVEMENTS["vip_member"]["reward"]
        new.append(ACHIEVEMENTS["vip_member"]["name"])
    if new:
        save_db()
        bot.send_message(int(user_id), f"🏆 Достижение получено: {', '.join(new)}! Награда зачислена.")

@bot.message_handler(func=lambda m: m.text == "📜 Достижения")
def show_achievements(message):
    user_id = message.from_user.id
    user = get_user(user_id)
    text = "🏆 <b>ВАШИ ДОСТИЖЕНИЯ</b>\n\n"
    for key, ach in ACHIEVEMENTS.items():
        status = "✅" if key in user['achievements'] else "❌"
        text += f"{status} <b>{ach['name']}</b>: {ach['desc']} (+{format_number(ach['reward'])})\n"
    bot.send_message(message.chat.id, text)

# ==================== ЕЖЕДНЕВНЫЕ ЗАДАНИЯ ====================
def check_daily_quest(user_id):
    user = get_user(user_id)
    now_date = now_moscow().date()
    quest = user.get('daily_quests')
    if not quest or quest.get('date') != now_date.isoformat():
        quests_pool = [
            {"task": "Заработать 500 000 LS", "target": 500000, "type": "earn", "reward": 100000},
            {"task": "Сыграть 5 игр", "target": 5, "type": "games", "reward": 75000},
            {"task": "Перевести 100 000 LS другому", "target": 100000, "type": "transfer", "reward": 50000}
        ]
        new_quest = random.choice(quests_pool)
        user['daily_quests'] = {
            "date": now_date.isoformat(),
            "task": new_quest["task"],
            "target": new_quest["target"],
            "type": new_quest["type"],
            "progress": 0,
            "completed": False,
            "reward_taken": False,
            "reward": new_quest["reward"]
        }
        save_db()
        bot.send_message(user_id, f"📋 Новое ежедневное задание: {new_quest['task']}. Награда: {format_number(new_quest['reward'])} LS")

@bot.message_handler(func=lambda m: m.text == "📋 Ежедневные задания")
def show_quest(message):
    user_id = message.from_user.id
    check_daily_quest(user_id)
    user = get_user(user_id)
    quest = user.get('daily_quests', {})
    if not quest or quest.get('completed'):
        bot.send_message(message.chat.id, "✅ Задание уже выполнено или ещё не появилось.")
        return
    text = f"📋 <b>Ежедневное задание</b>\n{quest['task']}\nПрогресс: {quest.get('progress',0)}/{quest['target']}\nНаграда: {format_number(quest['reward'])} LS"
    if not quest.get('reward_taken') and quest.get('completed'):
        user['balance_ls'] += quest['reward']
        user['daily_quests']['reward_taken'] = True
        save_db()
        text += "\n\n✅ Награда получена!"
    bot.send_message(message.chat.id, text)

def update_quest_progress(user_id, qtype, value):
    user = get_user(user_id)
    quest = user.get('daily_quests')
    if not quest or quest.get('completed') or quest.get('type') != qtype:
        return
    quest['progress'] = min(quest['target'], quest.get('progress',0) + value)
    if quest['progress'] >= quest['target']:
        quest['completed'] = True
        save_db()
        bot.send_message(user_id, f"🎉 Задание выполнено! Введите 'Ежедневные задания' чтобы получить награду.")

# ==================== ИТОГОВЫЙ ЗАПУСК ====================
if __name__ == "__main__":
    print("✅ Бот успешно запущен и работает!")
    bot.infinity_polling()