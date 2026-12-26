from datetime import datetime, timedelta
import logging
from curl_cffi import requests
from fastapi.responses import HTMLResponse, JSONResponse
import base64
import urllib.parse
from zoneinfo import ZoneInfo

_LOGGER = logging.getLogger(__name__)

API_BASE = "https://api-poweron.toe.com.ua/api/a_gpv_g"
KYIV_TZ = ZoneInfo("Europe/Kyiv")

HEADERS = {
    "Host": "api-poweron.toe.com.ua",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:147.0) Gecko/20100101 Firefox/147.0",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "uk,en-US;q=0.9,en;q=0.8,ru;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Origin": "https://poweron.toe.com.ua",
    "DNT": "1",
    "Sec-GPC": "1",
    "Connection": "keep-alive",
    "Referer": "https://poweron.toe.com.ua/",
    "Sec-Fetch-Dest": "empty",
    "Sec-Fetch-Mode": "cors",
    "Sec-Fetch-Site": "same-site",
    "Priority": "u=0",
    "Pragma": "no-cache",
    "Cache-Control": "no-cache",
    "TE": "trailers"
}

def fix_timezone(value):
    """API віддає київський час з хибною позначкою UTC (Z): міняємо лише пояс, години не чіпаємо"""
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00')).replace(tzinfo=KYIV_TZ).isoformat()
    except (AttributeError, ValueError):
        # None, "unknown" або незнайомий формат віддаємо як є
        return value

def times_to_ranges(times):
    ranges = []
    if not times:
        return ranges
    sorted_times = sorted(datetime.strptime(t, "%H:%M") for t in times.keys())
    start_time = sorted_times[0]
    for i in range(1, len(sorted_times)):
        # Якщо різниця між поточним і попереднім часом більше 30 хв — це розрив
        if sorted_times[i] - sorted_times[i-1] > timedelta(minutes=30):
            ranges.append(f"{start_time.strftime('%H:%M')}-{sorted_times[i-1].strftime('%H:%M')}")
            start_time = sorted_times[i]
    # Додаємо останній діапазон
    ranges.append(f"{start_time.strftime('%H:%M')}-{sorted_times[-1].strftime('%H:%M')}")
    return ranges

def no_graph_response(group: str, kind: str):
    """API відповів, але графіків немає: ті самі поля, що й в успішній відповіді"""
    if kind and kind.lower() != "json":
        return HTMLResponse(content='<div class="gpv-empty">Графік відсутній</div>')
    return {
        "status": "ok",
        "group": group,
        # "unknown", а не None: шаблони HA перевіряють саме це значення
        "date_create": "unknown",
        "date_graph": "unknown",
        "times_off": {},
        "times_count": 0,
        # None - графіка немає, [] - графік є, але без відключень
        "ranges": None,
        "ranges_tomorrow": None,
        "tomorrow_create": None
    }

def toe_fetch_data(group: str, cityId, streetId, buildingNames: str, kind: str):
    buildingNames_ = buildingNames;
    buildingNames = urllib.parse.unquote(buildingNames)
    today = datetime.now()
    before = (today + timedelta(days=1)).strftime('%Y-%m-%d') + "T00:00:00%2B00:00" 
    after = (today - timedelta(days=1)).strftime('%Y-%m-%d') + "T12:00:00%2B00:00" 
    time = (cityId + streetId + buildingNames).replace('/', '')
    url = f"{API_BASE}?before={before}&after={after}&group[]={group}&time={time}&rnd={today.timestamp()}"    
    _LOGGER.debug("toe_fetch_data URL: %s", url)

    headers_local = HEADERS.copy()
    headers_local["X-debug-key"] = base64.b64encode((cityId +'/'+ streetId +'/'+ buildingNames_).encode('utf-8')).decode('utf-8')
    _LOGGER.debug("X-debug-key: %s", headers_local["X-debug-key"])

    try:
        with requests.Session(impersonate="firefox") as s:
            response = s.get(url, headers=headers_local, timeout=60)
            response.raise_for_status()
            data = response.json()
            if not data:  
              return "data empty"
            hydra = data['hydra:member']
            if not hydra:
                return no_graph_response(group, kind)

            today_index = 0
            tomorrow_index = -1
            tomorrow = today + timedelta(days=1)
            for idx, h in enumerate(hydra):
                d = datetime.fromisoformat(h.get('dateGraph', 'unknown').replace('Z', '+00:00'))
                if today.date() == d.date():
                    today_index = idx 
                if tomorrow.date() == d.date():
                    tomorrow_index = idx 

            # initialize variables
            times_count = 0
            times = []
            times_off = []
            ranges = []

            if hydra:
                item = hydra[today_index]
                date_create = fix_timezone(item.get('dateCreate', 'unknown'))
                date_graph = item.get('dateGraph', 'unknown')
                data_json = item.get('dataJson', {})              
              
                key = list(data_json.keys())[0]
                times = data_json[key]['times']
                times_count = len(times) 

                times_off = {
                    t: int(v)
                    for t, v in times.items()
                    if int(v) > 0
                }
                ranges = times_to_ranges(times_off)
            else:
                date_create = None
                date_graph = today.date().isoformat()


            ranges_tomorrow = None
            tomorrow_create = None  
            if tomorrow_index >= 0:
                item = hydra[tomorrow_index] 
                tomorrow_create = fix_timezone(item.get('dateCreate', None))
                data_json = item.get('dataJson', {})              
                key = list(data_json.keys())[0]
                times = data_json[key]['times']
                times_off2 = {
                    t: int(v)
                    for t, v in times.items()
                    if int(v) > 0
                }
                ranges_tomorrow = times_to_ranges(times_off2)


            if not kind or kind.lower() == "json" :
                return {
                    "status": "ok",
                    "group": group,
                    "date_create": date_create,
                    "date_graph": date_graph,
                    "times_off": times_off,
                    "times_count": times_count,
                    "ranges": ranges,
                    "ranges_tomorrow": ranges_tomorrow,
                    "tomorrow_create": tomorrow_create
                }
                        
            html = f"""
            <div class="gpv-group" data-group="{group}">
                <div class="gpv-meta">
                    <span class="gpv-date-create">{date_create}</span>
                    <span class="gpv-date-graph">{date_graph}</span>
                    <span class="gpv-times-count">{times_count}</span>
                </div>
                <div class="gpv-times">
                    {"".join(f'<div class="gpv-time" data-time="{t}" data-value="{v}">{t}={v}</div>' for t, v in times_off.items())}
                </div>
            </div>
            """
            return HTMLResponse(content=html)
    except Exception as e:
        _LOGGER.error("Помилка отримання даних з RF TOE API для групи %s: %s", group, e)
        return None
