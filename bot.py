from telebot import TeleBot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, Message
from logic import *
import schedule
import threading
import time
import os
import cv2
from config import *
import random

bot = TeleBot(API_TOKEN)

def gen_markup(id):
    markup = InlineKeyboardMarkup()
    markup.row_width = 1
    markup.add(InlineKeyboardButton("Получить!", callback_data=id))
    return markup

def gen_bonus_markup():
    markup = InlineKeyboardMarkup()
    markup.row_width = 1
    markup.add(InlineKeyboardButton("Купить экстра-бонус", callback_data="buy_bonus"))
    return markup

@bot.callback_query_handler(func=lambda call: True)
def callback_query(call):
    user_id = call.message.chat.id
    
    # Обработка получения картинки
    if call.data.isdigit():
        prize_id = call.data
        if manager.get_winners_count(prize_id) < 3:
            res = manager.add_winner(user_id, prize_id)
            if res:
                img = manager.get_prize_img(prize_id)
                with open(f'img/{img}', 'rb') as photo:
                    bot.send_photo(user_id, photo, caption="Поздравляем! Ты получил картинку!")
            else:
                bot.send_message(user_id, 'Ты уже получил картинку!')
        else:
            # Если пользователь не успел получить картинку, предлагаем купить экстра-бонус
            bot.send_message(user_id, "К сожалению, ты не успел получить картинку! Но ты можешь купить экстра-бонус за свои бонусы.", reply_markup=gen_bonus_markup())
    
    # Обработка покупки экстра-бонуса
    elif call.data == "buy_bonus":
        bonus_count = manager.get_user_bonus_count(user_id)
        if bonus_count >= 50:  # Проверяем, достаточно ли бонусов для покупки
            # Списываем бонусы
            # Здесь можно добавить логику выдачи экстра-бонуса
            bot.send_message(user_id, "Поздравляем! Ты купил экстра-бонус! Теперь ты можешь получить любую картинку.")
            # TODO: Реализовать выдачу экстра-бонуса
        else:
            bot.send_message(user_id, f"У тебя недостаточно бонусов для покупки экстра-бонуса. У тебя {bonus_count} бонусов, а нужно 50.")


def send_message():
    prize_id, img = manager.get_random_prize()[:2]
    manager.mark_prize_used(prize_id)
    hide_img(img)
    for user in manager.get_users():
        with open(f'hidden_img/{img}', 'rb') as photo:
            bot.send_photo(user, photo, reply_markup=gen_markup(id = prize_id))

def send_missed_prize(user_id, prize_id):
    """Отправка пропущенной картинки пользователю"""
    img = manager.get_prize_img(prize_id)
    with open(f'img/{img}', 'rb') as photo:
        bot.send_photo(user_id, photo, caption="Вот твоя пропущенная картинка! Спасибо за покупку экстра-бонуса!")
        

def shedule_thread():
    schedule.every(SEND_INTERVAL).seconds.do(send_message) # Здесь ты можешь задать периодичность отправки картинок
    while True:
        schedule.run_pending()
        time.sleep(1)

@bot.message_handler(commands=['start'])
def handle_start(message):
    user_id = message.chat.id
    if user_id in manager.get_users():
        bot.reply_to(message, "Ты уже зарегестрирован!")
    else:
        manager.add_user(user_id, message.from_user.username)
        bot.reply_to(message, """Привет! Добро пожаловать!
Тебя успешно зарегистрировали!
Каждые несколько минут тебе будут приходить новые картинки и у тебя будет шанс их получить!
Для этого нужно быстрее всех нажать на кнопку 'Получить!'
 
Только три первых пользователя получат картинку!""")

@bot.message_handler(commands=['add_image'])
def handle_add_image(message: Message):
    """Административная команда для добавления новых картинок"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "У вас нет прав для выполнения этой команды.")
        return
    
    # Проверяем, есть ли прикрепленные изображения
    if not message.photo:
        bot.reply_to(message, "Пожалуйста, пришлите изображение вместе с командой /add_image")
        return
    
    # Сохраняем изображение
    file_id = message.photo[-1].file_id
    file_info = bot.get_file(file_id)
    downloaded_file = bot.download_file(file_info.file_path)
    
    # Генерируем уникальное имя файла
    filename = f"{int(time.time())}_{random.randint(1000, 9999)}.jpg"
    filepath = f"img/{filename}"
    
    # Сохраняем файл на диск
    with open(filepath, 'wb') as new_file:
        new_file.write(downloaded_file)
    
    # Добавляем запись в базу данных
    manager.add_prize([(filename,)])
    
    bot.reply_to(message, f"Изображение успешно добавлено! ID: {filename}")
        
@bot.message_handler(commands=['rating'])
def handle_rating(message):
    res = manager.get_rating()
    res = [f'| @{x[0]:<11} | {x[1]:<11}|\n{"_"*26}' for x in res]
    res = '\n'.join(res)
    res = f'|USER_NAME    |COUNT_PRIZE|\n{"_"*26}\n' + res
    bot.send_message(message.chat.id, res)

@bot.message_handler(commands=['set_interval'])
def handle_set_interval(message: Message):
    """Административная команда для изменения интервала отправки картинок"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "У вас нет прав для выполнения этой команды.")
        return
    
    try:
        # Извлекаем значение интервала из сообщения
        interval = int(message.text.split()[1])
        # Здесь можно добавить логику изменения интервала в конфигурации
        # Пока просто отправляем подтверждение
        bot.reply_to(message, f"Интервал отправки изменен на {interval} секунд.")
    except (IndexError, ValueError):
        bot.reply_to(message, "Пожалуйста, укажите значение интервала в секундах. Пример: /set_interval 120")

@bot.message_handler(commands=['get_my_score'])
def handle_get_my_score(message):
    user_id = message.chat.id
    bonus_count = manager.get_user_bonus_count(user_id)
    bot.send_message(user_id, f"У вас {bonus_count} бонусов.")

@bot.message_handler(commands=['settings'])
def handle_settings(message: Message):
    """Административная команда для настройки бота"""
    if message.chat.id != ADMIN_ID:
        bot.reply_to(message, "У вас нет прав для выполнения этой команды.")
        return
    
    # Здесь можно реализовать интерфейс для изменения настроек
    # Например, через inline-кнопки или дополнительные команды
    bot.reply_to(message, f"""Текущие настройки бота:
Интервал отправки: {SEND_INTERVAL} секунд
Бонусов за победу: {BONUS_AMOUNT}

Для изменения настроек используйте команды:
/set_interval [секунды] - изменить интервал отправки
/set_bonus [количество] - изменить количество бонусов за победу""")
    
@bot.message_handler(commands=['get_my_collage'])
def get_my_collage(message):
    user_id = message.chat.id
    # Получаем изображения пользователя
    info = manager.get_winners_img(user_id)
    prizes = [x[0] for x in info]
    
    if not prizes:
        bot.send_message(user_id, "У вас пока нет выигранных изображений.")
        return
    
    # Получаем все изображения
    image_paths = os.listdir('img')
    full_image_paths = []
    
    for img in image_paths:
        if img in prizes:
            full_image_paths.append(f'img/{img}')
        else:
            # Проверяем существование скрытого изображения
            hidden_path = f'hidden_img/{img}'
            if os.path.exists(hidden_path):
                full_image_paths.append(hidden_path)
            else:
                full_image_paths.append(f'img/{img}')
    
    try:
        # Создаем коллаж
        collage = create_collage(full_image_paths)
        
        # Сохраняем коллаж во временный файл
        temp_file = f'temp_collage_{user_id}.jpg'
        cv2.imwrite(temp_file, collage)
        
        # Отправляем коллаж пользователю
        with open(temp_file, 'rb') as photo:
            bot.send_photo(user_id, photo, caption="Ваш коллаж с выигранными изображениями!")
        
        # Удаляем временный файл
        os.remove(temp_file)
        
    except Exception as e:
        bot.send_message(user_id, f"Произошла ошибка при создании коллажа: {str(e)}")
    


def polling_thread():
    bot.polling(none_stop=True)

if __name__ == '__main__':
    manager = DatabaseManager(DATABASE)
    manager.create_tables()

    polling_thread = threading.Thread(target=polling_thread)
    polling_shedule  = threading.Thread(target=shedule_thread)

    polling_thread.start()
    polling_shedule.start()
  
