import os, asyncio, logging, aiohttp, psutil, time
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# Настройки
API_TOKEN = "8605217808:AAE9VYYe4_zoToeHicT0OPYZ1L6qJm1QAtY"
bot = Bot(token=API_TOKEN)
dp = Dispatcher()
app = FastAPI(title="ObanAnime Ultimate Engine")
start_time = time.time()

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
logging.basicConfig(level=logging.INFO)

# --- АДМИНКА И ЛОГИКА ---

@dp.message(Command("start"))
async def cmd_start(m: types.Message):
    await m.answer(
        "💎 **ObanAnime Server v3.0 ONLINE**\n\n"
        "Я теперь вижу любые видео (даже как файлы).\n"
        "Отправь мне аниме, и я сделаю Stream-link."
    )

@dp.message(Command("stats"))
async def cmd_stats(m: types.Message):
    uptime = time.strftime("%H:%M:%S", time.gmtime(time.time() - start_time))
    cpu = psutil.cpu_percent()
    ram = psutil.virtual_memory().percent
    await m.answer(f"📊 **Статус системы:**\nUptime: {uptime}\nCPU: {cpu}%\nRAM: {ram}%")

# Ловим и видео, и документы-видео
@dp.message(F.video | (F.document.content_type.startswith("video/")))
async def handle_video(m: types.Message):
    # Извлекаем file_id независимо от того, видео это или файл
    if m.video:
        file_id = m.video.file_id
        name = m.video.file_name or "video.mp4"
    else:
        file_id = m.document.file_id
        name = m.document.file_name

    # SERVER_URL из Render (если не задано, берем заглушку)
    base_url = os.getenv("SERVER_URL", "https://your-render-link.onrender.com").rstrip('/')
    stream_url = f"{base_url}/stream/{file_id}"
    
    await m.reply(
        f"✅ **Ссылка сгенерирована!**\n\n"
        f"📦 Файл: \n"
        f"🔗 URL: \n\n"
        f"__Вставь эту ссылку в свой Flutter плеер.__",
        parse_mode="Markdown"
    )

# --- ДВИЖОК СТРИМИНГА ---

@app.get("/")
async def health():
    return {"status": "working", "owner": "ObanStudio", "version": "3.0"}

@app.get("/stream/{file_id}")
async def stream_video(file_id: str):
    try:
        file = await bot.get_file(file_id)
        tg_url = f"https://api.telegram.org/file/bot{API_TOKEN}/{file.file_path}"
        
        async def gen():
            async with aiohttp.ClientSession() as s:
                async with s.get(tg_url) as r:
                    async for chunk in r.content.iter_chunked(1024 * 1024): # 1MB чанки
                        yield chunk
                        
        return StreamingResponse(gen(), media_type="video/mp4", headers={
            "Accept-Ranges": "bytes",
            "Content-Type": "video/mp4"
        })
    except Exception as e:
        logging.error(f"Error: {e}")
        raise HTTPException(status_code=500)

async def run():
    # Render использует переменную PORT
    port = int(os.environ.get("PORT", 10000))
    config = uvicorn.Config(app, host="0.0.0.0", port=port)
    server = uvicorn.Server(config)
    await asyncio.gather(dp.start_polling(bot), server.serve())

if __name__ == "__main__":
    asyncio.run(run())
