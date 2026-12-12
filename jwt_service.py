#!/usr/bin/env python3
# jwt_service.py - مكتبة جلب JWT Token (تعمل داخل app.py مباشرة)
# الإصدار: 3.0 - بدون Flask، بدون سيرفر منفصل

import os
import time
import uuid
import random
import json
import logging
import threading
import urllib3
import requests
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from datetime import datetime

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)

REQUEST_TIMEOUT = 15
CACHE_TTL = 36000
result_cache = {}
cache_lock = threading.Lock()

# ═══════════════ مفاتيح التشفير ═══════════════
KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEVICES_FILE = os.path.join(BASE_DIR, "devices.json")

session_pool = requests.Session()
adapter = requests.adapters.HTTPAdapter(
    pool_connections=200, pool_maxsize=1000,
    max_retries=requests.adapters.Retry(total=1, backoff_factor=0.3)
)
session_pool.mount('https://', adapter)
session_pool.mount('http://', adapter)

# ═══════════════ Protobuf ═══════════════
def _pb_varint(n):
    if n < 0: n = (1 << 64) + n
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n: b |= 0x80
        out.append(b)
        if not n: break
    return bytes(out)

def _pb_tag(f, w): return _pb_varint((f << 3) | w)

def _pb_field(f, v):
    if isinstance(v, bool): v = int(v)
    if isinstance(v, int): return _pb_tag(f, 0) + _pb_varint(v)
    if isinstance(v, str):
        d = v.encode('utf-8')
        return _pb_tag(f, 2) + _pb_varint(len(d)) + d
    if isinstance(v, (bytes, bytearray)):
        d = bytes(v)
        return _pb_tag(f, 2) + _pb_varint(len(d)) + d
    return b""

class Codec:
    @staticmethod
    def readvarint(blob, i):
        res = 0; sh = 0
        while i < len(blob):
            b = blob[i]; i += 1
            res |= (b & 0x7F) << sh
            if not (b & 0x80): break
            sh += 7
        return res, i

    @staticmethod
    def decode(blob):
        fields = {}; i = 0; n = len(blob)
        while i < n:
            try: key, i = Codec.readvarint(blob, i)
            except: break
            fn, wt = key >> 3, key & 0x07
            try:
                if wt == 0: val, i = Codec.readvarint(blob, i)
                elif wt == 2:
                    ln, i = Codec.readvarint(blob, i)
                    val = blob[i:i + ln]; i += ln
                elif wt == 5: val = blob[i:i + 4]; i += 4
                elif wt == 1: val = blob[i:i + 8]; i += 8
                else: break
            except: break
            fields.setdefault(fn, []).append(val)
        return fields

def _aes_encrypt_sync(payload, key, iv):
    return AES.new(key, AES.MODE_CBC, iv).encrypt(pad(payload, AES.block_size))

# ═══════════════ version_config ═══════════════
def version_config_sync(region_pref="ME"):
    try:
        try:
            from google_play_scraper import app as play_scraper
            res = play_scraper('com.dts.freefireth', lang='hi', country='id')
            app_version = res.get("version", "1.134.21")
        except Exception:
            app_version = "1.134.21"
        api_url = (
            f"https://version.ggwhitehawk.com/live/ver.php?version={app_version}"
            f"&lang=ar&device=android&channel=android&appstore=googleplay"
            "&region=ME&whitelist_version=1.3.0&whitelist_sp_version=1.0.0"
        )
        r = session_pool.get(api_url, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        data = r.json()
        rv = data.get("latest_release_version")
        cv = data.get("remote_version")
        su = data.get("server_url")
        if not rv or not cv or not su: return None
        return (rv, cv, su)
    except Exception as e:
        logger.warning(f"[version_config] {e}")
        return None

# ═══════════════ get_access_token ═══════════════
def get_access_token_sync(uid, password):
    url = "https://100067.connect.garena.com/oauth/guest/token/grant"
    hdrs = {
        "Host": "100067.connect.garena.com",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 12; SM-G998B Build/SP1A.210812.016)",
        "Content-Type": "application/x-www-form-urlencoded",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "close"
    }
    data = {
        "uid": uid, "password": password,
        "response_type": "token", "client_type": "2",
        "client_secret": "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3",
        "client_id": "100067"
    }
    for _ in range(5):
        try:
            r = session_pool.post(url, headers=hdrs, data=data, timeout=REQUEST_TIMEOUT)
            if r.status_code == 200:
                d = r.json()
                oid, at = d.get("open_id"), d.get("access_token")
                pl = d.get("platform", 4)
                if oid and at: return oid, at, pl
            if r.status_code == 429:
                time.sleep(0.5); continue
        except Exception: pass
        time.sleep(0.3)
    return None

# ═══════════════ devices ═══════════════
def get_device_for_account(account_identifier):
    devices = {}
    if os.path.exists(DEVICES_FILE):
        try:
            with open(DEVICES_FILE, "r", encoding="utf-8") as f:
                devices = json.load(f)
        except Exception: pass
    acc_key = str(account_identifier)
    if acc_key in devices: return devices[acc_key]

    device_list = [
        ("Samsung", "SM-G998B", "Adreno (TM) 660", "Android OS 12 / API-31"),
        ("Xiaomi", "2201122G", "Adreno (TM) 730", "Android OS 13 / API-33"),
        ("Realme", "RMX3700", "Mali-G710", "Android OS 14 / API-34"),
        ("OnePlus", "CPH2451", "Adreno (TM) 740", "Android OS 13 / API-33"),
        ("OPPO", "CPH2611", "Adreno (TM) 720", "Android OS 14 / API-34"),
        ("Vivo", "V2203", "Mali-G710", "Android OS 12 / API-31"),
        ("Poco", "M2102J20SG", "Adreno (TM) 660", "Android OS 13 / API-33"),
    ]
    brand, model, gpu, os_ver = random.choice(device_list)
    new_device = {
        "unique_device_id": f"Google|{str(uuid.uuid4())}",
        "brand": brand, "model": model,
        "gpu_renderer": gpu, "system_software": os_ver,
        "screen_width": random.choice([1080, 1440, 720, 1280]),
        "screen_height": random.choice([2400, 3200, 1600, 2400]),
        "screen_dpi": str(random.randint(300, 420)),
        "memory": random.randint(2800, 6500),
        "processor_details": f"ARM64 FP ASIMD AES VMH | {random.randint(2200, 3200)} | {random.randint(6, 12)}",
        "client_ip": f"{random.randint(103, 223)}.{random.randint(10, 250)}.{random.randint(10, 250)}.{random.randint(10, 250)}"
    }
    devices[acc_key] = new_device
    try:
        with open(DEVICES_FILE, "w", encoding="utf-8") as f:
            json.dump(devices, f, indent=4)
    except Exception: pass
    return new_device

# ═══════════════ build payload ═══════════════
def build_majorlogin_payload(open_id, access_token, platform, client_version, device_info):
    try:
        reg = str(device_info.get("region") or "ME").upper()
        unique_device_id = str(device_info.get("unique_device_id") or f"Google|{uuid.uuid4()}")
        client_ip = str(device_info.get("client_ip") or f"41.235.{random.randint(1,254)}.{random.randint(1,254)}")
        event_time = str(datetime.now())[:-7]

        p = bytearray()
        p += _pb_field(3, event_time); p += _pb_field(4, "free fire")
        p += _pb_field(5, 1); p += _pb_field(7, str(client_version or "1.132.21"))
        p += _pb_field(8, "Android OS 9 / API-28 (PQ3A.190605.09022056/3793265)")
        p += _pb_field(9, "Handheld"); p += _pb_field(10, "Mobinil")
        p += _pb_field(11, "WIFI"); p += _pb_field(12, 1280)
        p += _pb_field(13, 720); p += _pb_field(14, "240")
        p += _pb_field(15, "x86-64 SSE3 SSE4.1 SSE4.2 AVX AVX2 | 2865 | 4")
        p += _pb_field(16, 3946); p += _pb_field(17, "Adreno (TM) 750")
        p += _pb_field(18, "OpenGL ES 3.1 v1"); p += _pb_field(19, unique_device_id)
        p += _pb_field(20, client_ip); p += _pb_field(21, "ar")
        p += _pb_field(22, open_id); p += _pb_field(23, "4")
        p += _pb_field(24, "Handheld"); p += _pb_field(25, "samsung SM-S9110")
        p += _pb_field(26, reg); p += _pb_field(29, access_token)
        p += _pb_field(30, 1); p += _pb_field(41, "Mobinil")
        p += _pb_field(42, "WIFI"); p += _pb_field(57, "7428b253defc164018c604a1ebbfebdf")
        p += _pb_field(60, 15998); p += _pb_field(61, 14735)
        p += _pb_field(62, 2519); p += _pb_field(63, 726)
        p += _pb_field(64, 1288); p += _pb_field(65, 2959)
        p += _pb_field(66, 15570); p += _pb_field(67, 15998)
        p += _pb_field(73, 2); p += _pb_field(74, "/data/app/com.dts.freefireth-uqo-9WlWuNQS9LlodHOa2A==/lib/arm")
        p += _pb_field(76, 1); p += _pb_field(77, "b8e0cd5e295eee42f5860d3c86e483dd|/data/app/com.dts.freefireth-uqo-9WlWuNQS9LlodHOa2A==/base.apk")
        p += _pb_field(78, 3); p += _pb_field(79, 1)
        p += _pb_field(81, "32"); p += _pb_field(83, "2019121229")
        p += _pb_field(85, 3); p += _pb_field(86, "OpenGLES2")
        p += _pb_field(87, 4095); p += _pb_field(88, 4)
        p += _pb_field(92, 18792); p += _pb_field(93, "android")
        p += _pb_field(94, "KqsHT2BX/2X8D1d2lhiN0gx3oSTXPVl0SdvlueDERM8Y2KliSx+YtxKUm8KPsbF00PgiIUbghTF1twyEBwPBRXurbx70UHRUs+bCG4fg4Je/3g8m")
        p += _pb_field(95, 111207); p += _pb_field(96, '{"cur_rate":null,"support_etc2":false}')
        p += _pb_field(97, 1); p += _pb_field(98, 1)
        p += _pb_field(99, "4"); p += _pb_field(100, "4")
        p += _pb_field(102, "WCXLTFYBWAf]P]VX(Q]![TZj\\a")
        p += _pb_field(104, 9249); p += _pb_field(105, 1)
        p += _pb_field(106, "https://dl.gmc.freefiremobile.com/live/ABHotUpdates/|https://core-gmc.freefiremobile.com/live/ABHotUpdates/|ac2c27398b1d5d95a4b6b6e04fa94066")
        p += _pb_field(107, "1.eaed02dd9f66cfa5")
        return _aes_encrypt_sync(bytes(p), KEY, IV)
    except Exception as e:
        logger.error(f"[build_payload] {e}")
        return None

# ═══════════════ MajorLogin ═══════════════
def parse_major(raw):
    for off in (0, 4, 8, 12, 16, 20, 24, 28, 32, 48, 64):
        blob = raw[off:]
        if len(blob) < 32: continue
        f = Codec.decode(blob)
        if 1 in f and 8 in f and 22 in f and 23 in f:
            return f
    return None

def send_majorlogin_sync(data, release_version, server_url):
    try:
        url = f"{server_url}MajorLogin" if server_url.endswith('/') else f"{server_url}/MajorLogin"
        hdrs = {
            'User-Agent': 'UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)',
            'Connection': 'Keep-Alive', 'Accept-Encoding': 'gzip',
            'Content-Type': 'application/x-www-form-urlencoded',
            'Expect': '100-continue', 'X-Unity-Version': '2018.4.12f1',
            'X-GA-SV': '1789535859', 'X-GA': 'v1 1',
            'ReleaseVersion': str(release_version)
        }
        r = session_pool.post(url, headers=hdrs, data=data, timeout=REQUEST_TIMEOUT, verify=False)
        if r.status_code != 200: return None
        content = r.content
        if len(content) < 40: return None
        f = parse_major(content)
        if not f: return None
        account_id = None
        if 1 in f and isinstance(f[1][0], int) and f[1][0] > 0:
            account_id = int(f[1][0])
        token = None
        if 8 in f and isinstance(f[8][0], (bytes, bytearray)):
            try: token = f[8][0].decode("utf-8", "ignore")
            except: token = None
        if not account_id or not token: return None
        timestamp = int(f[21][0]) if 21 in f and isinstance(f[21][0], int) else int(time.time())
        aes_ak = bytes(f[22][0]) if 22 in f and isinstance(f[22][0], (bytes, bytearray)) else KEY
        iv_i = bytes(f[23][0]) if 23 in f and isinstance(f[23][0], (bytes, bytearray)) else IV
        region = f[5][0].decode("utf-8", "ignore") if 5 in f and isinstance(f[5][0], (bytes, bytearray)) else "ME"
        url_field = f[10][0].decode("utf-8", "ignore") if 10 in f and isinstance(f[10][0], (bytes, bytearray)) else server_url
        class R: pass
        res = R()
        res.account_id = account_id; res.token = token
        res.server_time = timestamp; res.aes_ak = aes_ak
        res.iv_i = iv_i; res.region = region; res.url = url_field
        return res
    except Exception as e:
        logger.error(f"[send_majorlogin] {e}")
        return None

# ═══════════════ GetLoginData ═══════════════
def get_login_data_sync(client_url, payload, jwt):
    try:
        url = f"{client_url}/GetLoginData"
        headers = {
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Accept": "*/*", "Accept-Encoding": "deflate, gzip",
            "X-GA-SV": str(int(time.time())),
            "Authorization": f"Bearer {jwt}",
            "X-GA": "v1 1", "ReleaseVersion": "OB55",
            "Content-Type": "application/x-www-form-urlencoded",
            "X-Unity-Version": "2018.4.12f1"
        }
        r = session_pool.post(url, headers=headers, data=payload, verify=False, timeout=REQUEST_TIMEOUT)
        if r.status_code == 200 and r.content: return r.content
        return None
    except Exception as e:
        logger.error(f"[GetLoginData] {e}")
        return None

def parse_logindata(raw, key, iv):
    for off in (0, 4, 8, 12, 16, 24, 32, 48, 64):
        blob = raw[off:]
        if len(blob) < 16: continue
        try:
            dec = unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(blob), 16)
        except Exception: continue
        if dec:
            f = Codec.decode(dec)
            if f and (14 in f or 32 in f or 4 in f): return f
    for off in (0, 4, 8, 16, 32, 64):
        f = Codec.decode(raw[off:])
        if f and (14 in f or 32 in f or 4 in f): return f
    return None

# ═══════════════ الدالة الرئيسية ═══════════════
def fetch_jwt_token_direct(uid, password):
    """جلب JWT Token مباشرة (بدون cache)"""
    try:
        vc = version_config_sync("ME")
        if not vc:
            logger.error("[JWT] version_config failed"); return None
        rv, cv, su = vc

        tok = get_access_token_sync(uid, password)
        if not tok:
            logger.error("[JWT] access_token failed"); return None
        oid, at, pl = tok

        dev = get_device_for_account(uid)
        payload = build_majorlogin_payload(oid, at, pl, cv, dev)
        if not payload:
            logger.error("[JWT] build_payload failed"); return None

        ml = send_majorlogin_sync(payload, rv, su)
        if not ml:
            logger.error("[JWT] MajorLogin failed"); return None

        url = ml.url or su
        if not url.startswith(("http://", "https://")):
            url = "https://" + url

        ld = get_login_data_sync(url, payload, ml.token)
        if not ld:
            logger.error("[JWT] GetLoginData failed"); return None

        gl = parse_logindata(ld, ml.aes_ak, ml.iv_i)
        if not gl:
            logger.error("[JWT] parse_logindata failed"); return None

        def gv(n):
            v = gl.get(n)
            if v is None: return None
            if isinstance(v, list): v = v[0]
            return v

        def gs(n):
            v = gv(n)
            return v.decode() if isinstance(v, bytes) else v

        if not gs(14) or not gs(32):
            logger.error("[JWT] missing ip:port"); return None

        logger.info(f"[JWT] ✅ Token for {uid}: {ml.token[:50]}...")
        return ml.token
    except Exception as e:
        logger.error(f"[JWT] Error: {e}")
        return None

# ═══════════════ الواجهة الرئيسية (Cache + Thread) ═══════════════
def get_token_sync(uid, password, region="ME"):
    """جلب التوكن مع cache - تستخدمها app.py"""
    cache_key = f"{uid}:{password}"
    with cache_lock:
        if cache_key in result_cache:
            return result_cache[cache_key].get("token")

    token = fetch_jwt_token_direct(uid, password)
    if token:
        with cache_lock:
            result_cache[cache_key] = {
                "status": "success",
                "token": token,
                "timestamp": time.time()
            }
    return token

# ═══════════════ Background Cache Updater (يبدأ عند أول طلب) ═══════════════
_updater_started = False
_updater_lock = threading.Lock()

def _background_cache_updater():
    while True:
        time.sleep(CACHE_TTL)
        logger.info("[Cache] Refreshing...")
        with cache_lock:
            keys = list(result_cache.keys())
        for key in keys:
            try:
                uid, password = key.split(":", 1)
                fresh = fetch_jwt_token_direct(uid, password)
                if fresh:
                    with cache_lock:
                        result_cache[key] = {
                            "status": "success",
                            "token": fresh,
                            "timestamp": time.time()
                        }
                    logger.info(f"[Cache] ✅ Refreshed {uid}")
            except Exception as e:
                logger.error(f"[Cache] {key}: {e}")

def _ensure_updater():
    global _updater_started
    with _updater_lock:
        if not _updater_started:
            threading.Thread(target=_background_cache_updater, daemon=True).start()
            _updater_started = True

# ═══════════════ دالة مساعدة للتشخيص ═══════════════
def get_cache_info():
    with cache_lock:
        return {
            "cached_accounts": len(result_cache),
            "cache_ttl": CACHE_TTL,
            "updater_running": _updater_started,
            "accounts": list(result_cache.keys())
        }