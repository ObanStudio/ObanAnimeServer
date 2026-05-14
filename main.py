import os, asyncio, logging, aiohttp, psutil, time
from aiogram import Bot, Dispatcher, types, F, html
from aiogram.filters import Command
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# --- КОНФИГУРАЦИЯ ---
API_TOKEN = "8605217808:AAE9VYYe4_zoToeHicT0OPYZ1L6qJm1QAtY"
# Твой ID для админки (добавь свой ID сюда, если хочешь ограничить доступ)
ADMIN_IDS = [] 

bot = Bot(token=API_TOKEN)
dp = Dispatcher()
app = FastAPI(title="ObanAnime Ultimate Engine")
start_time = time.time()

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("ObanStudio")

# --- ЛОГИКА БОТА ---

@dp.message(Command("start"))
async def cmd_start(m: types.Message):
    await m.answer(
        f"💎 <b>ObanAnime Server v4.0 ONLINE</b>\n\n"
        f"Статус: 🟢 Работает\n"
        f"Режим: 🚀 Стриминг видео\n\n"
        f"Кидай видео или файл, и я мгновенно создам ссылку.",
        parse_mode="HTML"
    )

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    uptime = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    await m.answer(
        f"📊 <b>Статус сервера:</b>\n"
        f"⏱ Uptime: <code>{uptime}</code>\n"
        f"⚡ CPU: <code>{cpu}%</code>\n"
        f"🧠 RAM: <code>{ram}%</code>",
        parse_mode="HTML"
    )

@dp.message(F.video | (F.document.content_type.startswith("video/")))
async def handle_video(m: types.Message):
    # Извлечение данных файла
    if m.video:
        file_id = m.video.file_id
        name = m.video.file_name or "video_from_oban.mp4"
    else:
        file_id = m.document.file_id
        name = m.document.file_name or "file_video.mp4"

    # Пытаемся получить URL сервера из Render
    # Если его нет, используем стандартный домен Render (замени на свой актуальный)
    base_url = os.getenv("SERVER_URL", "https://obananime-server.onrender.com").rstrip('/')
    stream_url = f"{base_url}/stream/{file_id}"
    
    # Используем HTML, чтобы ничего не 'ломалось'
    response = (
        f"✅ <b>Ссылка успешно сгенерирована!</b>\n\n"
        f"📦 <b>Файл:</b> <code>{html.quote(name)}</code>\n"
        f"🔗 <b>URL:</b> <code>{stream_url}</code>\n\n"
        f"<i>Скопируй ссылку и вставь в Flutter плеер.</i>"
    )
    
    await m.reply(response, parse_mode="HTML")

# --- СТРИМИНГОВЫЙ ДВИЖОК ---

@app.get("/")
async def health():
    return {"status": "ok", "project": "ObanAnime", "year": 2026}

@app.get("/stream/{file_id}")
async def stream_video(file_id: str):
    try:
        file = await bot.get_file(file_id)
        tg_url = f"https://api.telegram.org/file/bot{API_TOKEN}/{file.file_path}"
        
        async def video_generator():
            # Таймаут 10 минут на сессию для длинных серий
            timeout = aiohttp.ClientTimeout(total=600)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(tg_url) as response:
                    if response.status != 200:
                        logger.error(f"TG API Error: {response.status}")
                        return
                    
                    # Чанки по 1МБ для быстрой перемотки
                    async for chunk in response.content.iter_chunked(1024 * 1024):
                        yield chunk
                        
        return StreamingResponse(
            video_generator(), 
            media_type="video/mp4",
            headers={
                "Accept-Ranges": "bytes",
                "Content-Type": "video/mp4",
                "Access-Control-Allow-Origin": "*"
            }
        )
    except Exception as e:
        logger.error(f"Streaming error: {e}")
        raise HTTPException(status_code=500, detail="Streaming Failed")

# --- ЗАПУСК ---

async def run_server():
    port = int(os.environ.get("PORT", 10000))
    # Логгируем запуск для Render
    logger.info(f"Starting server on port {port}")
    config = uvicorn.Config(app, host="0.0.0.0", port=port, log_level="info")
    server = uvicorn.Server(config)
    await asyncio.gather(dp.start_polling(bot), server.serve())

if __name__ == "__main__":
    asyncio.run(run_server())
