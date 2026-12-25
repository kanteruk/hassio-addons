from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import HTMLResponse
from fastapi.security import APIKeyHeader
from playwright.async_api import async_playwright
from rf_toe_client import toe_fetch_data
from urllib.parse import urlsplit
import asyncio
import json
import logging
import secrets

_LOGGER = logging.getLogger(__name__)

OPTIONS_PATH = "/data/options.json"

def clean_token(value):
    """Прибирає пробіли та необов'язковий префікс Bearer"""
    value = (value or "").strip()
    if value[:7].lower() == "bearer ":
        value = value[7:].strip()
    return value

def load_token():
    """Токен доступу з налаштувань доповнення"""
    try:
        with open(OPTIONS_PATH, encoding="utf-8") as f:
            return clean_token(json.load(f).get("token"))
    except FileNotFoundError:
        return ""

API_TOKEN = load_token()
if not API_TOKEN:
    _LOGGER.warning("Token is not set, access is open to everyone on the network")
auth_header = APIKeyHeader(name="Authorization", auto_error=False)

def require_token(authorization: str = Depends(auth_header)):
    # Токен не заданий - працюємо без перевірки
    if not API_TOKEN:
        return
    if not secrets.compare_digest(
        clean_token(authorization).encode("utf-8"), API_TOKEN.encode("utf-8")
    ):
        raise HTTPException(401, "Invalid or missing token", headers={"WWW-Authenticate": "Bearer"})

# Перевірка токена діє на всі ендпоінти
app = FastAPI(dependencies=[Depends(require_token)])

def check_url(url: str):
    """Лише веб-адреси: file:// та інші схеми відкрили б локальні файли"""
    try:
        scheme = urlsplit(url).scheme
    except ValueError:
        raise HTTPException(400, "Invalid URL")
    if scheme not in ("http", "https"):
        raise HTTPException(403, "Only http/https URLs are allowed")

async def run_in_thread(func, *args, **kwargs):
    """Запуск синхронної функції у асинхронному FastAPI"""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, lambda: func(*args, **kwargs))
    
@app.get("/fetch", response_class=HTMLResponse)
async def fetch_page(
    url: str = Query(..., description="URL to load"),
    selector: str = Query(None, description="CSS selector to extract"),
    timeout: int =  Query(60, description="Timeout in seconds")
):
    check_url(url)

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            args=[
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-software-rasterizer"
            ]
        )
        try:
            page = await browser.new_page()

            # Завантажуємо сторінку і чекаємо завершення JS
            await page.goto(url, timeout=timeout*1000, wait_until="networkidle")
            await page.wait_for_load_state("domcontentloaded")
            await page.wait_for_timeout(1000)

            # Якщо передано selector — повертаємо елементи
            if selector:
                try:
                    await page.wait_for_selector(selector, timeout=5000)
                    elements = await page.query_selector_all(selector)
                    results = [await el.inner_html() for el in elements]
                    return HTMLResponse("".join(results))
                except:
                    return HTMLResponse("")

            # Інакше повертаємо всю сторінку
            content = await page.content()
            return HTMLResponse(content)
        finally:
            await browser.close()

@app.get("/rf_toe")
async def rf_toe(
    group: str = Query(..., description="Group to fetch"),
    cityId: str = Query(..., description="cityId param"),
    streetId: str = Query(..., description="streetId param"),
    buildingNames: str = Query(..., description="buildingNames param"),
    kind: str = Query('json', description="kind format json or html")
):
    data = await run_in_thread(toe_fetch_data, group, cityId, streetId, buildingNames, kind)
    if data is None:
        return {"status": "500", "message": "Failed to fetch data"}
    else:
        return data
   
@app.get("/")
async def root():
    return {"status": "ok", "message": "RF Addon FastAPI Server is running"}
