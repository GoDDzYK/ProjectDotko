import aiohttp
import asyncio
import logging
import os
import re
import random
from dotenv import load_dotenv
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import FSInputFile, URLInputFile, BufferedInputFile
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext

load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)

BOT_TOKEN = os.getenv("BOT_TOKEN")

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


class DotaQuiz(StatesGroup):
    mmr = State()
    fav_hero = State()
    your_pose = State()


VALID_POS = ('1', '2', '3', '4', '5')


# ===================================== DOTA 2 HEROES =====================================================
heroes_cache = set()


def normalize_hero_name(text: str) -> str:
    return (
        text.strip()
        .lower()
        .replace("ё", "е")
        .replace("-", " ")
        .replace("'", "")
    )

async def load_heroes():
    global heroes_cache

    if heroes_cache:
        return heroes_cache

    url = "https://api.opendota.com/api/heroes"

    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            response.raise_for_status()
            heroes = await response.json()

    result = set()

    for hero in heroes:
        localized = hero.get("localized_name", "")
        internal = hero.get("name", "")

        if localized:
            result.add(normalize_hero_name(localized))

        if internal.startswith("npc_dota_hero_"):
            short_name = internal.replace("npc_dota_hero_", "").replace("_", " ")
            result.add(normalize_hero_name(short_name))

    heroes_cache = result
    return heroes_cache

# ===================================== DOTA 2 HEROES =====================================================


@dp.message(Command("quiz"))
async def quiz_command(message: types.Message, state: FSMContext):
    await state.clear()
    await message.answer("Введи свой MMR числом:")
    await state.set_state(DotaQuiz.mmr)

@dp.message(DotaQuiz.mmr, Command("cancel"))
@dp.message(DotaQuiz.your_pose, Command("cancel"))
@dp.message(DotaQuiz.fav_hero, Command("cancel"))
async def cancel_command(message: types.Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state is None:
        await message.answer("Сейчас нет активной формы.")
        return

    await state.clear()
    await message.answer("Анкета отменена.")

@dp.message(DotaQuiz.your_pose, F.text.lower() == 'назад')
async def back_to_mmr(message: types.Message, state: FSMContext):
    await state.set_state(DotaQuiz.mmr)
    await message.answer('Окей, давай изменим MMR. Введи число:')

@dp.message(DotaQuiz.fav_hero, F.text.lower() == 'назад')
async def back_to_pose(message: types.Message, state: FSMContext):
    await state.set_state(DotaQuiz.your_pose)
    await message.answer('Окей, давай изменим позицию. Введи число:')

@dp.message(DotaQuiz.mmr, F.text.startswith('/'))
@dp.message(DotaQuiz.your_pose, F.text.startswith('/'))
@dp.message(DotaQuiz.fav_hero, F.text.startswith('/'))
async def quiz_command_block(message: types.Message, state: FSMContext):
    await message.answer("Сначала заполни анкету или нажми /cancel: ")

@dp.message(DotaQuiz.mmr)
async def mmr_state(message: types.Message, state: FSMContext):
    text = message.text.strip()

    if not text.isdigit():
        await message.answer("Неправильно введён MMR. Введи число от 1 до 18000:")
        return

    mmr = int(text)

    if not 1 <= mmr <= 18000:
        await message.answer('MMR должен быть в диапазоне от 1 до 18000!')
        return
    
    await state.update_data(mmr = mmr)
    await message.answer("Какая мейн поз? Введи от 1 до 5:")
    await state.set_state(DotaQuiz.your_pose)


@dp.message(DotaQuiz.your_pose)
async def you_pose_state(message: types.Message, state: FSMContext):
    pos = message.text.strip()
    if pos not in VALID_POS:
        await message.answer('Я не понял позицию - введи от 1 до 5:')
        return

    await state.update_data(your_pose = pos)
    await message.answer("Какой мейн?")
    await state.set_state(DotaQuiz.fav_hero)


@dp.message(DotaQuiz.fav_hero)
async def fav_hero_state(message: types.Message, state: FSMContext):
    hero_input = normalize_hero_name(message.text)

    heroes = await load_heroes()

    if hero_input not in heroes:
        await message.answer("Такого героя не нашел. Попробуй еще раз")
        return

    await state.update_data(fav_hero = hero_input)
    data = await state.get_data()

    print(data)
    await message.answer(f"Теперь я знаю о тебе всё, Дота плеер!!! \nММР:{data["mmr"]}\nМейн поз:{data["your_pose"]}\nМейн герой:{data["fav_hero"]}")
    await state.clear()

    

async def main():
    """Запуск бота"""
    logging.info("Starting bot")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())