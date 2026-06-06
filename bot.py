# bot.py — ваш основной файл
import asyncio
import os
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from dotenv import load_dotenv

# --- ЗАГРУЗКА ПЕРЕМЕННЫХ ОКРУЖЕНИЯ ---
load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN")
MANAGER_CHAT_ID = int(os.getenv("MANAGER_CHAT_ID"))

# --- НАСТРОЙКА ЛОГИРОВАНИЯ ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# --- ИНИЦИАЛИЗАЦИЯ БОТА И ДИСПЕТЧЕРА ---
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(storage=storage)

# --- МАШИНА СОСТОЯНИЙ (ДЛЯ СБОРА ДАННЫХ) ---
class ShiftForm(StatesGroup):
    city = State()
    full_name = State()
    date = State()
    start_time = State()
    duration = State()
    phone = State()

class ComplexForm(StatesGroup):
    waiting_for_text = State()

# --- ОБРАБОТЧИК КОМАНДЫ /start ---
@dp.message(CommandStart())
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Открыть смену", callback_data="open_shift")],
        [InlineKeyboardButton(text="❓ Сложный вопрос", callback_data="complex_question")]
    ])
    await message.answer("Выберите действие:", reply_markup=keyboard)

# --- ВЕТКА "ОТКРЫТЬ СМЕНУ" ---
@dp.callback_query(F.data == "open_shift")
async def start_shift_form(callback: CallbackQuery, state: FSMContext):
    await callback.message.answer("Введите ваш город:")
    await state.set_state(ShiftForm.city)
    await callback.answer()

@dp.message(ShiftForm.city)
async def process_city(message: Message, state: FSMContext):
    await state.update_data(city=message.text)
    await message.answer("Введите ваши ФИО полностью:")
    await state.set_state(ShiftForm.full_name)

@dp.message(ShiftForm.full_name)
async def process_full_name(message: Message, state: FSMContext):
    await state.update_data(full_name=message.text)
    await message.answer("Введите дату смены в формате ГГГГ-ММ-ДД (например, 2026-06-15):")
    await state.set_state(ShiftForm.date)

@dp.message(ShiftForm.date)
async def process_date(message: Message, state: FSMContext):
    await state.update_data(date=message.text)
    await message.answer("Введите время начала смены в формате ЧЧ:ММ (например, 09:00):")
    await state.set_state(ShiftForm.start_time)

@dp.message(ShiftForm.start_time)
async def process_start_time(message: Message, state: FSMContext):
    await state.update_data(start_time=message.text)
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="12 часов", callback_data="duration_12"),
         InlineKeyboardButton(text="24 часа", callback_data="duration_24")]
    ])
    await message.answer("Выберите длительность смены:", reply_markup=keyboard)
    await state.set_state(ShiftForm.duration)

@dp.callback_query(ShiftForm.duration)
async def process_duration(callback: CallbackQuery, state: FSMContext):
    duration = "12" if callback.data == "duration_12" else "24"
    await state.update_data(duration=duration)
    await callback.message.answer("Введите ваш контактный номер телефона (с +7):")
    await state.set_state(ShiftForm.phone)
    await callback.answer()

@dp.message(ShiftForm.phone)
async def process_phone(message: Message, state: FSMContext):
    await state.update_data(phone=message.text)
    data = await state.get_data()

    report = (f"📋 **НОВАЯ ЗАЯВКА НА СМЕНУ**\n\n"
              f"👤 ФИО: {data['full_name']}\n"
              f"🌆 Город: {data['city']}\n"
              f"📅 Дата: {data['date']}\n"
              f"⏰ Начало: {data['start_time']}\n"
              f"🕒 Длительность: {data['duration']} часов\n"
              f"📞 Телефон: {data['phone']}\n"
              f"🆔 Chat ID: `{message.from_user.id}`\n"
              f"👤 Username: @{message.from_user.username or 'нет'}")

    try:
        await bot.send_message(chat_id=MANAGER_CHAT_ID, text=report, parse_mode="Markdown")
        await message.answer("✅ Ваша заявка принята! Менеджер свяжется с вами в ближайшее время.")
        logger.info(f"Заявка от {message.from_user.id} отправлена менеджеру.")
    except Exception as e:
        logger.error(f"Ошибка отправки менеджеру: {e}")
        await message.answer("❌ Произошла ошибка. Попробуйте позже.")
    await state.clear()

# --- ВЕТКА "СЛОЖНЫЙ ВОПРОС" ---
@dp.callback_query(F.data == "complex_question")
async def start_complex_form(callback: CallbackQuery, state: FSMContext):
    await state.set_state(ComplexForm.waiting_for_text)
    await callback.message.answer("Опишите вашу проблему. Я перешлю ваш запрос менеджеру.")
    await callback.answer()

@dp.message(ComplexForm.waiting_for_text)
async def process_complex_text(message: Message, state: FSMContext):
    user_text = message.text
    report = (f"🔧 **СЛОЖНЫЙ ВОПРОС**\n\n"
              f"От: @{message.from_user.username or 'нет'} (ID: `{message.from_user.id}`)\n"
              f"Текст: {user_text}")

    try:
        await bot.send_message(chat_id=MANAGER_CHAT_ID, text=report, parse_mode="Markdown")
        await message.answer("✅ Ваш вопрос передан менеджеру. Ответ придёт в ближайшее время.")
        logger.info(f"Сложный вопрос от {message.from_user.id} передан.")
    except Exception as e:
        logger.error(f"Ошибка отправки сложного вопроса: {e}")
        await message.answer("❌ Ошибка. Попробуйте позже.")
    await state.clear()

# --- КОМАНДА ОТМЕНЫ (ОПЦИОНАЛЬНО) ---
@dp.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("Нет активного действия для отмены.")
        return
    await state.clear()
    await message.answer("Действие отменено. Напишите /start для начала.")

# --- ЗАПУСК БОТА ---
async def run_bot():
    logger.info("Запуск бота...")
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(run_bot())