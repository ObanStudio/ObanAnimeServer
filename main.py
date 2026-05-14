import os
import asyncio
import logging
import aiohttp
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
from dotenv import load_dotenv

# Загрузка переменных (если есть .env)
load_dotenv()

# Настройки доступа
API_TOKEN = "8605217808:AAE9VYYe4_zoToeHicT0OPYZ1L6qJm1QAtY"
bot = Bot(token=API_TOKEN)
dp = Dispatcher()
app = FastAPI(title="ObanAnime Streaming Engine", version="2.0.0")

# Настройка CORS (чтобы Flutter-приложение могло подключаться)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Логирование для отладки на Render
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ObanServer")

# --- СЕКЦИЯ ТЕЛЕГРАМ БОТА ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    logger.info(f"User {message.from_user.id} started the bot")
    await message.answer(
        "💎 **ObanAnime Server запущен!**\n\n"
        "Теперь я готов генерировать ссылки для стриминга.\n"
        "Просто перешли мне видео из своего хранилища, и я дам тебе прямой URL для плеера."
    )

@dp.message(F.video)
async def handle_video(message: types.Message):
    file_id = message.video.file_id
    file_name = message.video.file_name or "video.mp4"
    
    # SERVER_URL подтягивается из настроек Render
    server_url = os.getenv("SERVER_URL", "https://obananime-server.onrender.com").rstrip('/')
    stream_url = f"{server_url}/stream/{file_id}"
    
    response_text = (
        f"🎬 **Видео обработано успешно!**\n\n"
        f"📦 Файл: `{file_name}`\n"
        f"🔗 Ссылка для приложения:\n"
        f"`{stream_url}`"
    )
    
    await message.reply(response_text, parse_mode="MarkdownV2")

# --- СЕКЦИЯ СТРИМИНГОВОГО API ---

@app.get("/")
async def root():
    return {
        "status": "online",
        "project": "ObanAnime",
        "owner": "ObanStudio",
        "message": "Streaming server is ready"
    }

@app.get("/stream/{file_id}")
async def stream_video(file_id: str):
    """
    Основная функция: берет файл из Telegram и передает его в плеер по кусочкам.
    """
    try:
        # Запрашиваем путь к файлу у Telegram API
        file_info = await bot.get_file(file_id)
        tg_url = f"https://api.telegram.org/file/bot{API_TOKEN}/{file_info.file_path}"
        
        async def video_generator():
            async with aiohttp.ClientSession() as session:
                async with session.get(tg_url) as response:
                    if response.status == 200:
                        # Читаем чанками по 512КБ для плавности
                        async for chunk in response.content.iter_chunked(1024 * 512):
                            yield chunk
                    else:
                        logger.error(f"Telegram API returned status {response.status}")

        return StreamingResponse(
            video_generator(), 
            media_type="video/mp4",
            headers={
                "Accept-Ranges": "bytes",
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
            }
        )
    except Exception as e:
        logger.error(f"Streaming error: {str(e)}")
        raise HTTPException(status_code=500, detail="Ошибка при стриминге файла")

# --- ЗАПУСК ВСЕЙ СИСТЕМЫ ---

async def main_runner():
    # Render автоматически назначает PORT, берем его или ставим 10000 по умолчанию
    port = int(os.environ.get("PORT", 10000))
    
    # Настройка сервера Uvicorn
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
    server = uvicorn.Server(config)
    
    # Запускаем бота и веб-сервер одновременно в одном процессе
    logger.info("Запуск бота и сервера...")
    await asyncio.gather(
        dp.start_polling(bot),
        server.serve()
    )

if __name__ == "__main__":
    try:
        asyncio.run(main_runner())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Сервер остановлен.")
