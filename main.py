import asyncio
import os
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from yt_dlp import YoutubeDL

#audit (logging)
logging.basicConfig(level=logging.INFO)

#TOKEN
TOKEN = ""

#dictionaries with translations
LEXICON = {
    "en": {
        "choose_lang": "Please choose your language:",
        "greet": "✅Bot is ready! Send me a link to a YouTube video",
        "ask_format": "Video or Audio?",
        "wait": "⏳Downloading, please wait...",
        "almost_ready": "🚀Almost ready...",
        "error_link": "❌Error: Link not found. Send the link again",
        "too_big": "❌File too big. Telegram limit is 50 MB",
        "error_gen": "❌Error:",
        "video_btn": "🎬 Video",
        "audio_btn": "🎵 Audio"
    },
    "ru": {
        "choose_lang": "Пожалуйста, выберите язык:",
        "greet": "✅Бот готов! Пришли мне ссылку на YouTube видео",
        "ask_format": "Видео или Аудио?",
        "wait": "⏳Скачиваю, подожди...",
        "almost_ready": "🚀Почти готово...",
        "error_link": "❌Ошибка: Ссылка не найдена. Отправь ее заново",
        "too_big": "❌Файл слишком большой. Лимит Telegram - 50 МБ",
        "error_gen": "❌Ошибка:",
        "video_btn": "🎬Видео",
        "audio_btn": "🎵Аудио"
    },
    "jp": {
        "choose_lang": "言語を選択してください:",
        "greet": "✅準備完了！YouTubeのリンクを送ってください。",
        "ask_format": "ビデオかオーディオですか？",
        "wait": "⏳ダウンロード中、お待ちください...",
        "almost_ready": "🚀まもなく完了します...",
        "error_link": "❌エラー：リンクが見つかりません。もう一度送信してください",
        "too_big": "❌ファイルが大きすぎます。制限は50MBです",
        "error_gen": "❌エラー:",
        "video_btn": "🎬ビデオ",
        "audio_btn": "🎵オーディオ"
    },
    "zh": {
        "choose_lang": "请选择语言:",
        "greet": "✅机器人已就绪！请发送YouTube链接",
        "ask_format": "视频还是音频？",
        "wait": "⏳正在下载，请稍候...",
        "almost_ready": "🚀即将完成...",
        "error_link": "❌错误：未找到链接。请重新发送",
        "too_big": "❌文件太大。限制为 50 MB",
        "error_gen": "❌错误:",
        "video_btn": "🎬视频",
        "audio_btn": "🎵音频"
    }
}

#user states (url and language)
class UserState(StatesGroup):
    language = State()
    url = State()

async def download_media(url, user_id, format_type):
    folder = "downloads"
    if not os.path.exists(folder):
        os.makedirs(folder)

    #audio or video selection
    if format_type == "audio":
        ydl_opts = {
            "format": "m4a/bestaudio/best",
            "outtmpl": f"{folder}/{user_id}_%(id)s.%(ext)s",
            "noplaylist": True,
        }
    else:
        ydl_opts = {
            "format": "best[height<=720][ext=mp4]/best[ext=mp4]/best",
            "outtmpl": f"{folder}/{user_id}_%(id)s.%(ext)s",
            "noplaylist": True,
        }

    loop = asyncio.get_event_loop()
    with YoutubeDL(ydl_opts) as ydl:
        info = await loop.run_in_executor(None, lambda: ydl.extract_info(url, download=True))
        return ydl.prepare_filename(info), info.get("title", "Media")

#bot and dispatcher
bot = Bot(token=TOKEN)
dp = Dispatcher()

#keyboard generator for language selection
def get_lang_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="English 🇺🇸", callback_data="lang_en"),
            InlineKeyboardButton(text="Русский 🇷🇺", callback_data="lang_ru")
        ],
        [
            InlineKeyboardButton(text="日本語 🇯🇵", callback_data="lang_jp"),
            InlineKeyboardButton(text="中文 🇨🇳", callback_data="lang_zh")
        ]
    ])

#/start command - prompt to choose a language
@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    #show message in English by default
    await message.answer(LEXICON["en"]["choose_lang"], reply_markup=get_lang_keyboard())

#language selection processing
@dp.callback_query(F.data.startswith("lang_"))
async def process_language_selection(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    #extract language from callback_data
    selected_lang = callback.data.split("_")[1]

    #save language to state memory
    await state.update_data(language=selected_lang)

    #greeting in the selected language
    await callback.message.edit_text(LEXICON[selected_lang]["greet"])

#receive link and provide format selection buttons
@dp.message(F.text.contains("youtube.com") | F.text.contains("youtu.be"))
async def handle_video_link(message: types.Message, state: FSMContext):
    #get user data
    user_data = await state.get_data()
    #set English as default if no language is selected
    lang = user_data.get("language", "en")

    #store the URL
    await state.update_data(url=message.text)

    #create buttons in the appropriate language
    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=LEXICON[lang]["video_btn"], callback_data="format_video"),
            InlineKeyboardButton(text=LEXICON[lang]["audio_btn"], callback_data="format_audio")
        ]
    ])

    await message.answer(LEXICON[lang]["ask_format"], reply_markup=keyboard)

#format button click processing
@dp.callback_query(F.data.startswith("format_"))
async def process_format_selection(callback: types.CallbackQuery, state: FSMContext):
    await callback.answer()

    user_data = await state.get_data()
    url = user_data.get("url")
    lang = user_data.get("language", "en")

    if not url:
        await callback.message.edit_text(LEXICON[lang]["error_link"])
        return

    #clear ONLY the URL so the bot remembers the user's selected language
    await state.update_data(url=None)

    #video or audio?
    format_type = callback.data.split("_")[1]

    status_msg = await callback.message.edit_text(LEXICON[lang]["wait"])

    try:
        file_path, title = await download_media(url, callback.from_user.id, format_type)

        #check the result file size
        file_size = os.path.getsize(file_path) / (1024 * 1024)

        if file_size > 49:
            await status_msg.edit_text(f"{LEXICON[lang]['too_big']} ({file_size:.1f} MB)")
            os.remove(file_path)
            return

        await status_msg.edit_text(LEXICON[lang]["almost_ready"])

        media_file = types.FSInputFile(file_path)

        #send audio or video
        if format_type == "audio":
            await bot.send_audio(chat_id=callback.message.chat.id, audio=media_file, caption=f"🎵 {title}")
        else:
            await bot.send_video(chat_id=callback.message.chat.id, video=media_file, caption=f"🎬 {title}")

        os.remove(file_path)
        await status_msg.delete()

    except Exception as e:
        await status_msg.edit_text(f"{LEXICON[lang]['error_gen']} {str(e)}")
        logging.error(f"Loading error: {e}")


async def main():
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass