import re
import os
import json
import aiohttp
import asyncio
import html
from telethon import events, Button
from telethon.errors import MessageNotModifiedError
from database import cur, db
from config import PE_LIGHTNING, PE_CHECK, PE_GIFT, P_MONEY, P_INR, P_NO, P_YES, P_WARN, P_CART, P_STATS, bot, logger
from utils.keyboards import style_btn
from utils.states import get_user_lock

# SMM panel: https://cheapestsmmpanels.com (standard API v2)
def get_smm_url():
    return (os.getenv("SMM_API_URL") or "https://cheapestsmmpanels.com/api/v2").strip()

SMM_URL = get_smm_url()
FANSMM_URL = SMM_URL  # backward compat

def get_api_key():
    return (os.getenv("SMM_API_KEY") or os.getenv("CHEAPESTSMM_API_KEY") or "").strip()

_svc_cache = {"t": 0, "data": []}

async def panel_services(force=False):
    """Full service list from the panel (cached 10 min)."""
    import time
    if force or time.time() - _svc_cache["t"] > 600 or not _svc_cache["data"]:
        data = await fansmm_request({"action": "services"})
        if isinstance(data, list):
            _svc_cache.update(t=time.time(), data=data)
    return _svc_cache["data"]

async def panel_rate(service_id):
    for x in await panel_services():
        if str(x.get("service")) == str(service_id):
            return float(x.get("rate", 0))
    return None

async def fansmm_request(params: dict):
    """POST to the SMM panel API (CheapestSMMPanels)."""
    api_key = get_api_key()
    if not api_key:
        raise Exception("SMM_API_KEY not configured")
    url = get_smm_url()
    payload = dict(params)
    payload["key"] = api_key
    headers = {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
    }
    try:
        async with aiohttp.ClientSession(headers=headers) as session:
            async with session.post(url, data=payload, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                raw = await resp.text()
                if not raw or not raw.strip():
                    raise RuntimeError(f"Empty response (HTTP {resp.status}) from {url}")
                try:
                    data = json.loads(raw)
                except json.JSONDecodeError as je:
                    snippet = raw.strip().replace("\n", " ")[:180]
                    raise RuntimeError(f"Non-JSON response (HTTP {resp.status}) from {url}: {snippet}") from je
                if resp.status >= 400:
                    raise RuntimeError(f"HTTP {resp.status} from {url}: {data}")
                return data
    except Exception as e:
        logger.error(f"SMM panel API error: {e}")
        raise

# ── Category browsing ──

smm_request = fansmm_request
