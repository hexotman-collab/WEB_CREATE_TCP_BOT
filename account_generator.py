import asyncio
import json
import os
import time
import uuid
import random
import string
import hashlib
import hmac
import warnings
import socket
import sys
import threading
from datetime import datetime, timezone

import requests
import urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings("ignore")

# ═══════════════ DNS FIX ═══════════════
_ORIG_GETADDRINFO = socket.getaddrinfo
_GARENA_FAST_IPS = ["43.205.19.48", "34.124.234.158"]

def _patched_getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    if host == "100067.connect.garena.com":
        ip = random.choice(_GARENA_FAST_IPS)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, '', (ip, port))]
    if family == 0 or family == socket.AF_UNSPEC:
        family = socket.AF_INET
    return _ORIG_GETADDRINFO(host, port, family, type, proto, flags)

socket.getaddrinfo = _patched_getaddrinfo

# ═══════════════ CONFIG (ME ONLY) ═══════════════
REGION = "ME"
LANG = "ar"
LOGIN_HOST = "loginbp.ppmainecoonghj.com"
MAJOR_LOGIN_URL = f"https://{LOGIN_HOST}/MajorLogin"
DEFAULT_CLIENT_URL = "https://clientbp.ppmainecoonghj.com"
RELEASE_VERSION = "OB55"
UNITY_VERSION = "2018.4.12f1"
CLIENT_VERSION = "1.134.14"
MSDK_APP_VER = "1.134.14"
MSDK_VER_CODE = "2024010012"
MSDK_UA = f"GarenaMSDK/4.0.42(NX809J ;Android 9;en;US;app {MSDK_APP_VER} {MSDK_VER_CODE};)"
HKEY = "2ee44819e9b4598845141067b281621874d0d5d7af9d8f7e00c1e54715b7d1e3"
xK = b'Yg&tc%DEuh6%Zc^8'
xV = b'6oyZDr22E3ychjM%'

_GLOBAL_HTTP_SESSION = requests.Session()
_GLOBAL_HTTP_SESSION.verify = False
_adapter = requests.adapters.HTTPAdapter(pool_connections=300, pool_maxsize=300, max_retries=1)
_GLOBAL_HTTP_SESSION.mount("https://", _adapter)
_GLOBAL_HTTP_SESSION.mount("http://", _adapter)
_GLOBAL_HTTP_SESSION.headers.update({
    "Accept-Encoding": "gzip, deflate",
    "Connection": "Keep-Alive",
})

_PW_STASH: dict = {}

# ═══════════════ CRYPTO ═══════════════
def _gen_sig(payload: str) -> str:
    return hmac.new(HKEY.encode(), payload.encode(), hashlib.sha256).hexdigest()

def _aes_encrypt(data: bytes) -> bytes:
    return AES.new(xK, AES.MODE_CBC, xV).encrypt(pad(data, 16))

def EnV_VaRiAnT(n):
    d = []
    while True:
        b = n & 0x7F; n >>= 7
        if n: b |= 0x80
        d.append(b)
        if not n: break
    return bytes(d)

def ProToBuF(Fields):
    p = bytearray()
    for f, v in Fields.items():
        if isinstance(v, bool):
            p.extend(EnV_VaRiAnT((f << 3) | 0)); p.extend(EnV_VaRiAnT(1 if v else 0))
        elif isinstance(v, int):
            p.extend(EnV_VaRiAnT((f << 3) | 0)); p.extend(EnV_VaRiAnT(v))
        elif isinstance(v, str):
            d = v.encode()
            p.extend(EnV_VaRiAnT((f << 3) | 2)); p.extend(EnV_VaRiAnT(len(d))); p.extend(d)
        elif isinstance(v, (bytes, bytearray)):
            d = bytes(v)
            p.extend(EnV_VaRiAnT((f << 3) | 2)); p.extend(EnV_VaRiAnT(len(d))); p.extend(d)
    return bytes(p)

def _proto(fields: dict) -> bytes:
    out = bytearray()
    for f, v in fields.items():
        if isinstance(v, int):
            out += EnV_VaRiAnT((f << 3) | 0) + EnV_VaRiAnT(v)
        elif isinstance(v, (str, bytes)):
            b = v.encode() if isinstance(v, str) else v
            out += EnV_VaRiAnT((f << 3) | 2) + EnV_VaRiAnT(len(b)) + b
        elif isinstance(v, dict):
            nested = _proto(v)
            out += EnV_VaRiAnT((f << 3) | 2) + EnV_VaRiAnT(len(nested)) + nested
    return bytes(out)

def _first_varint(data: bytes, want: int):
    off = 0
    while off < len(data):
        key = shift = 0
        while True:
            b = data[off]; off += 1
            key |= (b & 0x7F) << shift
            if not (b & 0x80): break
            shift += 7
        fn, wt = key >> 3, key & 7
        if wt == 0:
            v = shift = 0
            while True:
                b = data[off]; off += 1
                v |= (b & 0x7F) << shift
                if not (b & 0x80): break
                shift += 7
            if fn == want: return v
        elif wt == 2:
            ln = shift = 0
            while True:
                b = data[off]; off += 1
                ln |= (b & 0x7F) << shift
                if not (b & 0x80): break
                shift += 7
            off += ln
        elif wt == 1: off += 8
        elif wt == 5: off += 4
        else: break
    return None

# ═══════════════ GENERATORS ═══════════════
def generate_password():
    chars = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    return f"SITAL-{''.join(random.choices(chars, k=26))}"

def get_server_time():
    try:
        r = requests.head("https://www.google.com", timeout=5)
        server_date = r.headers.get('Date')
        if server_date:
            dt = datetime.strptime(server_date, "%a, %d %b %Y %H:%M:%S GMT")
            server_ts = dt.replace(tzinfo=timezone.utc).timestamp()
            return int(server_ts), dt.strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        pass
    return int(time.time()), time.strftime("%Y-%m-%d %H:%M:%S")

# ═══════════════ GARENA AUTH ═══════════════
def guest_register(device_id, max_retries=15):
    for attempt in range(max_retries):
        try:
            password = generate_password()
            body = json.dumps({"app_id": 100067, "client_type": 2, "password": password, "source": 2}, separators=(',', ':'))
            headers = {
                "User-Agent": MSDK_UA, "Authorization": f"Signature {_gen_sig(body)}",
                "Accept": "application/json", "Content-Type": "application/json; charset=utf-8",
                "Host": "100067.connect.garena.com", "Connection": "Keep-Alive",
            }
            r = _GLOBAL_HTTP_SESSION.post("https://100067.connect.garena.com/api/v2/oauth/guest:register", headers=headers, data=body, timeout=2.0, verify=False)
            if r.status_code == 200:
                j = r.json()
                if "data" in j and "uid" in j["data"]:
                    uid = str(j["data"]["uid"])
                    _PW_STASH[uid] = password
                    return uid, password
            elif r.status_code == 429:
                time.sleep(0.5)
            else:
                time.sleep(0.3)
        except Exception:
            time.sleep(0.2)
    return None, None

def guest_token(uid, max_retries=8):
    pw = _PW_STASH.get(str(uid))
    if not pw: return None
    for attempt in range(max_retries):
        try:
            body = json.dumps({"client_id": 100067, "client_secret": HKEY, "client_type": 2, "password": pw, "response_type": "token", "uid": int(uid)}, separators=(',', ':'))
            headers = {
                "User-Agent": MSDK_UA, "Accept": "application/json",
                "Content-Type": "application/json; charset=utf-8",
                "Host": "100067.connect.garena.com", "Connection": "Keep-Alive",
            }
            r = _GLOBAL_HTTP_SESSION.post("https://100067.connect.garena.com/api/v2/oauth/guest/token:grant", headers=headers, data=body, timeout=2.0, verify=False)
            if r.status_code == 200:
                j = r.json()
                if "data" in j and "access_token" in j["data"]:
                    d = j["data"]
                    return {"access_token": d["access_token"], "open_id": d.get("open_id", "")}
            elif r.status_code in (400, 429):
                time.sleep(0.3)
            time.sleep(random.uniform(0.2, 0.5))
        except Exception:
            time.sleep(0.2)
    return None

# ═══════════════ PyL (ME ONLY) ═══════════════
def PyL(access_token, open_id, server_time_str):
    P = {}
    P[3] = server_time_str
    P[4] = "free fire"
    P[5] = 1
    P[7] = "1.134.14"
    P[8] = "Android OS 14 / API-34 (UP1A.231005.007/V816.0.15.0.UNQMIXM)"
    P[9] = "Handheld"
    P[10] = "WIFI"
    P[11] = "CarrierDataNetwork"
    P[12] = 1666
    P[13] = 750
    P[14] = "352"
    P[15] = "ARM64 FP ASIMD AES | 2400 | 8"
    P[16] = 5563
    P[17] = "Mali-G57 MC2"
    P[18] = "OpenGL ES 3.2"
    P[19] = "Google|9cc73f7a-91f6-40f6-87ec-5b67e597eb8c"
    P[20] = "14.242.36.36"
    P[21] = "ar"
    P[22] = open_id
    P[23] = "8"
    P[24] = "Handheld"
    P[25] = "Xiaomi 2312DRAABI"
    P[26] = "ME"
    P[29] = access_token
    P[30] = 1
    P[41] = "WIFI"
    P[42] = "Cellular"
    P[57] = "7428b253defc164018c604a1ebbfebdf"
    P[60] = 109685
    P[61] = 58294
    P[62] = 797
    P[63] = 18000
    P[64] = 58818
    P[65] = 109685
    P[66] = 58818
    P[67] = 109685
    P[73] = 2
    P[74] = "/data/app/~~cqQgpdMykLQEM3odipXatw==/com.dts.freefireth-G6e5yOt1dtuXG5Ambhj18g==/lib/arm64"
    P[76] = 1
    P[77] = "b8e0cd5e295eee42f5860d3c86e483dd|/data/app/~~cqQgpdMykLQEM3odipXatw==/com.dts.freefireth-G6e5yOt1dtuXG5Ambhj18g==/base.apk"
    P[78] = 3
    P[79] = 2
    P[81] = "64"
    P[83] = "2019121229"
    P[85] = 3
    P[86] = "OpenGLES2"
    P[87] = 4095
    P[88] = 8
    P[89] = b"FwQVTgUPX1UaUllDDwcWCRBpWAUOUgsvA1snWlBaO1kFYg=="
    P[90] = "City"
    P[91] = "C"
    P[92] = 8043
    P[93] = "android"
    P[94] = "KqsHT4XbSZhqerDNUhjbS3DxG/4+I62zQU2tZFJN91kBUICAlZ5yujshLKvjlk/KiShfKfis8EeB1PMhFHIodWPncZC4fCHYF3TcTwNj95aWY/S3"
    P[95] = 111207
    P[96] = '{"cur_rate":[60,90,120],"support_etc2":false}'
    P[97] = 1
    P[98] = 1
    P[99] = "4"
    P[100] = "4"
    P[102] = "GQ]        e"
    P[103] = 1
    P[104] = 45174
    P[105] = 1
    P[106] = "https://dl-bs.ggpolarbear.com/live/ABHotUpdates/|https://core-bs.ggpolarbear.com/live/ABHotUpdates/|a4332cb1c1a84e51dd77441e4856ed5a"
    P[107] = "1.9393e7b8e53e8aeb"
    return AES.new(xK, AES.MODE_CBC, xV).encrypt(pad(ProToBuF(P), 16))

def MajorLogin(payload, sync_ts, max_retries=10):
    headers = {
        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*", "Accept-Encoding": "deflate, gzip",
        "X-GA-SV": str(sync_ts), "Authorization": "Bearer ",
        "X-GA": "v1 1", "ReleaseVersion": RELEASE_VERSION,
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": "2018.4.12f1",
    }
    for attempt in range(max_retries):
        try:
            R = requests.post(MAJOR_LOGIN_URL, headers=headers, data=payload, timeout=2.5, verify=False)
            if R.status_code in (200, 201) and R.content and len(R.content) > 64:
                return R.content
            elif R.status_code in (400, 429):
                time.sleep(0.3)
            time.sleep(random.uniform(0.2, 0.5))
        except Exception:
            time.sleep(0.2)
    return None

def ExtractMajorLogin(ml_resp):
    if not ml_resp or len(ml_resp) <= 64: return None
    body = ml_resp[64:] if ml_resp[0] != 0x0a else ml_resp
    f = {}
    pos = 0; n = len(body)
    while pos < n:
        try:
            key = 0; shift = 0
            while True:
                b = body[pos]; pos += 1
                key |= (b & 0x7F) << shift
                if not (b & 0x80): break
                shift += 7
        except Exception: break
        fn = key >> 3; wt = key & 0x07
        try:
            if wt == 0:
                val = 0; shift = 0
                while True:
                    b = body[pos]; pos += 1
                    val |= (b & 0x7F) << shift
                    if not (b & 0x80): break
                    shift += 7
            elif wt == 2:
                ln = 0; shift = 0
                while True:
                    b = body[pos]; pos += 1
                    ln |= (b & 0x7F) << shift
                    if not (b & 0x80): break
                    shift += 7
                val = body[pos:pos + ln]; pos += ln
            elif wt == 5: val = body[pos:pos + 4]; pos += 4
            elif wt == 1: val = body[pos:pos + 8]; pos += 8
            else: break
        except Exception: break
        f.setdefault(fn, []).append(val)

    jwt_b = f.get(8, [None])[0]
    url_b = f.get(10, [None])[0]
    key_b = f.get(22, [None])[0]
    iv_b  = f.get(23, [None])[0]

    if not jwt_b or not isinstance(key_b, bytes) or not isinstance(iv_b, bytes): return None
    return {"jwt": jwt_b.decode(), "url": url_b.decode() if url_b else None, "key": key_b, "iv": iv_b}

FIELD22_HEX = ("47475245010101008202000048d0c6912766f3f72cedb7201cf7a7098d74888b9eb4070aec58e1cd29f26559fb3b8d32cc302d17c00fe629c20b94bece7b75867df5d2c63ad694fe754b06ca5f200fcc316532ee2d705c69d64e873a976d73f1bada85dedb1271bfd90f13e6eb1f607b197ea5741550829c40b5b9ab59f305fd460c462ac2ba9a50561b453053303105b3329e6aef4bf468da4ae276023c26fa39932d0ec40d874a849550e72f67b2f1e0974f835df6a8b5f3cd886483abd0da7cbccc6cd4df72aa5b104e63ea2bfeaf7b08d5176d2a9b128b8630468f625392397e2e43f63969e842f6e2c001c6da1cab2660eacaf8fdbc20520e1316a538406c480f3eefae89171f542b6aa5a8da797673764b0b05ac26a31511759cbdad6826ab621d208e0cf5282a76eb8453f8f768fd8d52dd408d64c0063149605de6af9b34bdf22202ea8d132cd797bbfb6ac72455000c493b18085957df0144f73b36b1aec77f8f5ca3c838d1c2b7e065db59df08b0e8b87dc6769a12ed8ed729c5a3c58468afc6f0c52604a3448b3dbca6a587ccff08bbdcd22e767169949942742142f52f837bfe97f49c801cad0b2d3fd22101188bd5e1dafeeabc4259abe0c7f2b96c5ded89eac5843e7cb95177755b6cf63edd6abaccf03fadcb7084988b2c28d7f3574da8775f6a2de3a429513837ad8319fefa6eb9bfaa1a1a8b06f9d58778c953ab1fc38b4569879416e65625d15ce233cbfffb2cbd56aeb16e07e05da7a52bff20f1d4e11643a328b28105ab74256507f9fccab3bfd0575b4b6fb0fdbeb448c9a1e4e780a4dfdabb2b487cd83f42764816d9a6f3e313349b95ce6fb5ca6dbb60d2f5c3b5157da94c84e2b7ce0e47e5dcbf4d7c146089b104979a5627e4f70a0a8d51a9ce358761119e0eb5ec3d2d7fea4f87227f9dfeaeb3a4ccd2b4cd38caa754c827d45ff0d00d520db11a49fdb6f0b4010203")
KEYSTREAM = [0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30,0x31,0x37,0x30,0x30,0x30,0x30,0x30,0x32,0x30]

def major_register(open_id, access_token, nickname, sync_ts, max_retries=10):
    encoded = "".join(chr(ord(c) ^ KEYSTREAM[i % len(KEYSTREAM)]) for i, c in enumerate(open_id))
    fields = {
        1: nickname, 2: access_token, 3: open_id, 5: 102000007,
        6: 4, 7: 1, 8: 4, 13: 1, 14: encoded.encode('latin1'), 15: LANG,
        16: 1, 20: CLIENT_VERSION, 21: 1, 22: bytes.fromhex(FIELD22_HEX),
    }
    proto = _proto(fields)
    payload = _aes_encrypt(proto)
    headers = {
        "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
        "Accept": "*/*", "X-GA-SV": str(sync_ts),
        "Authorization": "Bearer", "X-GA": "v1 1",
        "ReleaseVersion": RELEASE_VERSION,
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Unity-Version": UNITY_VERSION, "Host": LOGIN_HOST,
        "Connection": "Keep-Alive",
    }
    for attempt in range(max_retries):
        try:
            r = _GLOBAL_HTTP_SESSION.post(f"https://{LOGIN_HOST}/MajorRegister", data=payload, headers=headers, timeout=2.0, verify=False)
            if r.status_code == 200:
                aid = _first_varint(r.content, 3)
                if aid: return str(aid)
            elif r.status_code in (400, 429):
                time.sleep(0.3)
            time.sleep(random.uniform(0.2, 0.5))
        except Exception:
            time.sleep(0.2)
    return None

# ═══════════════ MAIN GENERATOR (للموقع) ═══════════════
def generate_account(bot_name, bio_text=""):
    """توليد حساب واحد (يُستدعى من الموقع)"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_generate_one_internal(bot_name))
    finally:
        loop.close()

async def _generate_one_internal(bot_name):
    sync_ts, sync_time_str = get_server_time()
    device_id = "02-" + str(uuid.uuid4())

    uid, password = await asyncio.to_thread(guest_register, device_id)
    if not uid: return {"success": False, "error": "فشل إنشاء الحساب (Guest Register)"}

    token_data = await asyncio.to_thread(guest_token, uid)
    if not token_data: return {"success": False, "error": "فشل جلب التوكن (Guest Token)"}

    open_id = token_data["open_id"]
    access_token = token_data["access_token"]

    account_id = await asyncio.to_thread(major_register, open_id, access_token, bot_name, sync_ts)
    if not account_id: return {"success": False, "error": "فشل التسجيل (MajorRegister)"}

    login_payload = await asyncio.to_thread(PyL, access_token, open_id, sync_time_str)
    ml = await asyncio.to_thread(MajorLogin, login_payload, sync_ts)
    if not ml: return {"success": False, "error": "فشل تسجيل الدخول (MajorLogin)"}

    ad = await asyncio.to_thread(ExtractMajorLogin, ml)
    if not ad: return {"success": False, "error": "فشل استخراج JWT"}

    return {
        "success": True,
        "uid": uid,
        "password": password,
        "account_id": account_id,
        "name": bot_name,
        "region": REGION,
    }