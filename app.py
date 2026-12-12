#!/usr/bin/env python3
# app.py - النسخة النهائية الكاملة (بدون أخطاء)

from flask import Flask, render_template_string, request, redirect, session, jsonify, send_file
import json, os, shutil, subprocess, hashlib, time, requests, base64, psutil, sys, zipfile, io, socket
import threading
from datetime import datetime, timedelta
from flask import send_from_directory
import jwt_service
from functools import wraps
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
try:
    import friend_service
except ImportError:
    friend_service = None

try:
    import account_generator
except ImportError:
    account_generator = None

try:
    import jwt_service
except ImportError:
    jwt_service = None

app = Flask(__name__)
app.secret_key = "SARGO_SECRET_KEY_2024"
app.permanent_session_lifetime = timedelta(minutes=30)
app.static_folder = 'static'
app.static_url_path = '/static'

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SORC_SOURCE_DIR = BASE_DIR
BOTS_STORAGE = os.path.join(BASE_DIR, 'bots_storage')
USERS_STORAGE = os.path.join(BOTS_STORAGE, 'users')
DATABASE_DIR = os.path.join(BASE_DIR, 'database')
ACTIVITY_FILE = os.path.join(DATABASE_DIR, 'activity.json')
SETTINGS_FILE = os.path.join(DATABASE_DIR, 'settings.json')

os.makedirs(BOTS_STORAGE, exist_ok=True)
os.makedirs(USERS_STORAGE, exist_ok=True)
os.makedirs(DATABASE_DIR, exist_ok=True)

USERS_FILE = os.path.join(DATABASE_DIR, 'users.json')
BOTS_FILE = os.path.join(DATABASE_DIR, 'bots.json')
LINKS_FILE = os.path.join(DATABASE_DIR, 'links.json')
PLAYERS_FILE = os.path.join(DATABASE_DIR, 'players.json')

MAX_BOT_NAME_LENGTH = 12
VERIFY_API_URL = "https://all-in-one-jwt.vercel.app/token"

DEFAULT_HELP_TEXT = """[b][c][00CED1]» CoMmAnDs «
[b][c][00CED1]!play 1 / 2
[b][c][00CED1]!join {code}
[b][c][00CED1]!spam {uid}
[b][c][00CED1]!evo => list
[b][c][00CED1]!evo {name} => equip
[b][c][00CED1]!info {uid}
[b][c][00CED1]!bio {uid}
[b][c][00CED1]!admin
[b][c][00CED1]!stop / !resume
[b][c][00CED1]!solo"""

_file_lock = threading.Lock()

# ==================== JWT Helper ====================
def get_jwt_from_service(uid, password):
    try:
        if jwt_service is None:
            print("[JWT] ❌ jwt_service غير مستورد")
            return None
        return jwt_service.get_token_sync(uid, password, "ME")
    except Exception as e:
        print(f"[JWT] ❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return None

# ==================== دوال البايو ====================
BIO_AES_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
BIO_AES_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
ME_BIO_URL = "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo"

BIO_REGION_URLS = {
    "BD": "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo",
    "BR": "https://client.us.freefiremobile.com/UpdateSocialBasicInfo",
    "EUROPE": "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo",
    "ID": "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo",
    "ME": "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo",
    "NA": "https://client.us.freefiremobile.com/UpdateSocialBasicInfo",
    "PK": "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo",
    "TW": "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo",
    "VN": "https://clientbp.ppmainecoonghj.com/UpdateSocialBasicInfo"
}

BIO_HEADERS = {
    "X-Unity-Version": "2018.4.11f1", "X-GA": "v1 1", "ReleaseVersion": "OB55",
    "Content-Type": "application/x-www-form-urlencoded",
    "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 11; SM-A305F)",
    "Connection": "Keep-Alive", "Accept-Encoding": "gzip"
}

def rishuxVarInt(n):
    result = []
    while True:
        byte = n & 127; n >>= 7
        if n: byte |= 128
        result.append(byte)
        if not n: break
    return bytes(result)

def rishuxBuildField(field_num, value):
    if isinstance(value, int):
        return rishuxVarInt((field_num << 3) | 0) + rishuxVarInt(value)
    if isinstance(value, (str, bytes)):
        if isinstance(value, str): value = value.encode("utf-8")
        return rishuxVarInt((field_num << 3) | 2) + rishuxVarInt(len(value)) + value
    raise ValueError("Unsupported protobuf field")

def rishuxBuildBio(bio):
    packet = bytearray()
    packet.extend(rishuxBuildField(2, 17))
    packet.extend(rishuxBuildField(5, b""))
    packet.extend(rishuxBuildField(6, b""))
    packet.extend(rishuxBuildField(8, bio))
    packet.extend(rishuxBuildField(9, 1))
    packet.extend(rishuxBuildField(11, b""))
    packet.extend(rishuxBuildField(12, b""))
    return bytes(packet)

def rishuxEncrypt(data):
    cipher = AES.new(BIO_AES_KEY, AES.MODE_CBC, BIO_AES_IV)
    return cipher.encrypt(pad(data, AES.block_size))

def update_bio_live(jwt_token, region, bio_text):
    try:
        region = region.upper()
        if region not in BIO_REGION_URLS: return {'success': False, 'error': f'منطقة غير مدعومة: {region}'}
        if len(bio_text) > 100: return {'success': False, 'error': 'البايو طويل جداً (الحد 100 حرف)'}
        plain = rishuxBuildBio(bio_text)
        encrypted = rishuxEncrypt(plain)
        headers = BIO_HEADERS.copy(); headers["Authorization"] = f"Bearer {jwt_token}"
        response = requests.post(BIO_REGION_URLS[region], headers=headers, data=encrypted, timeout=15, verify=False)
        if response.status_code == 200: return {'success': True, 'message': '✅ تم تعديل البايو بنجاح'}
        else: return {'success': False, 'error': f'فشل. كود: {response.status_code}'}
    except Exception as e: return {'success': False, 'error': str(e)}

def choose_emote(token, base_url, release_version="OB55"):
    try:
        headers = {
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Content-Type": "application/x-www-form-urlencoded", "X-Unity-Version": "2018.4.12f1",
            "X-GA-SV": str(int(time.time())), "X-GA": "v1 1", "ReleaseVersion": release_version,
            "Authorization": f"Bearer {token}", "Host": "clientbp.ppmainecoonghj.com",
        }
        response = requests.post(f"{base_url.rstrip('/')}/ChooseEmote", headers=headers, data=bytes.fromhex("CAF683222A25C7BEFEB51F59544DB313"), verify=False, timeout=10)
        return response.status_code == 200
    except Exception as e:
        print(f"[ChooseEmote] Error: {e}")
        return False

@app.route('/base_style.css')
def serve_base_style():
    """يقدم ملف CSS من المجلد الرئيسي (بجانب app.py)"""
    return send_from_directory(BASE_DIR, 'base_style.css')

# ==================== دوال مساعدة ====================
def render_file(filename, **context):
    file_path = os.path.join(BASE_DIR, filename)
    if not os.path.exists(file_path): return f"الملف {filename} غير موجود", 404
    with open(file_path, 'r', encoding='utf-8') as f: content = f.read()
    return render_template_string(content, **context)

def hash_password(password): return hashlib.sha256(password.encode()).hexdigest()

def get_data(file_path):
    with _file_lock:
        if not os.path.exists(file_path): return []
        try:
            with open(file_path, 'r', encoding='utf-8') as f: return json.load(f)
        except: return []

def save_data(file_path, data):
    with _file_lock:
        with open(file_path, 'w', encoding='utf-8') as f: json.dump(data, f, ensure_ascii=False, indent=4)

def get_users(): return get_data(USERS_FILE)
def save_users(users): save_data(USERS_FILE, users)
def get_bots(): return get_data(BOTS_FILE)
def save_bots(bots): save_data(BOTS_FILE, bots)
def get_links(): return get_data(LINKS_FILE)
def save_links(links): save_data(LINKS_FILE, links)
def get_players(): return get_data(PLAYERS_FILE)
def save_players(players): save_data(PLAYERS_FILE, players)

def get_settings():
    if not os.path.exists(SETTINGS_FILE):
        return {'maintenance': False, 'maintenance_message': 'الموقع في صيانة', 'maintenance_until': None}
    try:
        with open(SETTINGS_FILE, 'r', encoding='utf-8') as f: return json.load(f)
    except: return {'maintenance': False, 'maintenance_message': 'الموقع في صيانة', 'maintenance_until': None}

def save_settings(settings):
    save_data(SETTINGS_FILE, settings)

def render_maintenance(settings):
    message = settings.get('maintenance_message', 'الموقع في صيانة')
    until = settings.get('maintenance_until', '')
    until_html = f'<div class="until">الصيانة تنتهي: {until}</div>' if until else ''
    return f"""<!DOCTYPE html><html lang="ar" dir="rtl"><head><meta charset="UTF-8"><title>صيانة</title>
    <style>body {{ background: #0a0e17; color: #fff; font-family: 'Cairo', sans-serif; display: flex; justify-content: center; align-items: center; min-height: 100vh; margin: 0; text-align: center; }}
    .box {{ background: #0f1626; border: 1px solid #22d3ee; border-radius: 16px; padding: 50px 40px; max-width: 500px; }}
    .icon {{ font-size: 80px; color: #22d3ee; margin-bottom: 20px; }} h1 {{ color: #22d3ee; margin-bottom: 15px; }}
    p {{ color: #8899bb; line-height: 1.8; }} .until {{ color: #ff9800; font-weight: 700; margin-top: 20px; }}</style></head>
    <body><div class="box"><div class="icon">🔧</div><h1>الموقع في صيانة</h1><p>{message}</p>{until_html}</div></body></html>""", 503

def log_activity(user_id, username, action, details=""):
    activities = get_data(ACTIVITY_FILE)
    activities.append({'id': len(activities) + 1, 'user_id': user_id, 'username': username, 'action': action, 'details': details, 'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S')})
    if len(activities) > 1000: activities = activities[-1000:]
    save_data(ACTIVITY_FILE, activities)

def get_activities(): return get_data(ACTIVITY_FILE)

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session: return redirect('/')
        if 'last_activity' in session:
            last = datetime.strptime(session['last_activity'], '%Y-%m-%d %H:%M:%S')
            if datetime.now() - last > timedelta(minutes=30):
                session.clear(); return redirect('/')
        session['last_activity'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        return f(*args, **kwargs)
    return decorated_function

@app.before_request
def check_maintenance():
    exempt_paths = ['/login', '/logout', '/', '/static/']
    if request.path.startswith('/static/') or request.path in exempt_paths: return None
    if request.path.startswith('/admin'): return None
    settings = get_settings()
    if settings.get('maintenance'):
        until = settings.get('maintenance_until')
        if until:
            try:
                until_dt = datetime.strptime(until, '%Y-%m-%d %H:%M:%S')
                if datetime.now() > until_dt:
                    settings['maintenance'] = False; settings['maintenance_until'] = None
                    save_settings(settings); return None
            except: pass
        if session.get('is_admin'): return None
        return render_maintenance(settings)
    return None

def get_player_info_from_api(uid):
    try:
        name, region, level = friend_service.get_player_info(uid)
        return {'name': name, 'region': region, 'level': level}
    except: return {'name': 'غير معروف', 'region': 'N/A', 'level': 'N/A'}

def send_friend_request_via_api(account_uid, account_password, target_uid):
    default_info = {'name': 'غير معروف', 'region': 'N/A', 'level': 'N/A'}
    if friend_service is None:
        return {'status': 'error', 'message': '❌ ملف friend_service.py غير موجود', 'player_info': default_info}
    try:
        token = get_jwt_from_service(account_uid, account_password)
        if not token:
            return {'status': 'error', 'message': '❌ فشل جلب التوكن', 'player_info': default_info}
        try:
            res = friend_service.send_friend_request(token, target_uid)
        except Exception as fe:
            return {'status': 'error', 'message': f'❌ خطأ في friend_service: {fe}', 'player_info': default_info}
        if res is None:
            return {'status': 'error', 'message': '❌ friend_service أرجع None', 'player_info': default_info}
        if isinstance(res, tuple) and len(res) >= 2:
            success, message = res[0], res[1]
        elif isinstance(res, dict):
            success = res.get('success', False)
            message = res.get('message', '')
        else:
            success, message = False, f"نتيجة غير متوقعة: {res}"
        try:
            player_info = get_player_info_from_api(target_uid) or default_info
        except Exception:
            player_info = default_info
        return {'status': 'success' if success else 'error', 'message': '✅ تم الإرسال' if success else f'❌ {message}', 'player_info': player_info}
    except Exception as e:
        return {'status': 'error', 'message': f'❌ خطأ غير متوقع: {e}', 'player_info': default_info}

def remove_friend_via_api(account_uid, account_password, target_uid):
    default_info = {'name': 'غير معروف', 'region': 'N/A', 'level': 'N/A'}
    if friend_service is None:
        return {'status': 'error', 'message': '❌ friend_service.py غير موجود', 'player_info': default_info}
    try:
        token = get_jwt_from_service(account_uid, account_password)
        if not token:
            return {'status': 'error', 'message': '❌ فشل جلب التوكن', 'player_info': default_info}
        try:
            res = friend_service.remove_friend(token, target_uid)
        except Exception as fe:
            return {'status': 'error', 'message': f'❌ خطأ: {fe}', 'player_info': default_info}
        if res is None:
            return {'status': 'error', 'message': '❌ friend_service أرجع None', 'player_info': default_info}
        if isinstance(res, tuple) and len(res) >= 2:
            success, message = res[0], res[1]
        elif isinstance(res, dict):
            success = res.get('success', False)
            message = res.get('message', '')
        else:
            success, message = False, f"نتيجة غير متوقعة: {res}"
        try:
            player_info = get_player_info_from_api(target_uid) or default_info
        except Exception:
            player_info = default_info
        return {'status': 'success' if success else 'error', 'message': '✅ تم الحذف' if success else f'❌ {message}', 'player_info': player_info}
    except Exception as e:
        return {'status': 'error', 'message': f'❌ خطأ: {e}', 'player_info': default_info}

def copy_entire_folder(src, dst):
    try:
        if os.path.exists(dst): shutil.rmtree(dst)
        shutil.copytree(src, dst)
        return True
    except: return False

def update_config_file(bot_path, uid, password, bot_name, display_name, admin_uid="9230844760"):
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        config['account'] = config.get('account', {})
        config['account']['uid'] = uid; config['account']['password'] = password
        config['bot'] = config.get('bot', {})
        config['bot']['name'] = bot_name; config['bot']['display_name'] = display_name; config['bot']['admin_uid'] = admin_uid
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        return True
    except: return False

def create_acces_file(bot_path, uid, password, region="ME"):
    try:
        with open(os.path.join(bot_path, 'acces.txt'), 'w', encoding='utf-8') as f:
            f.write(f"uid={uid}\npassword={password}\n")
        return True
    except: return False

def check_admin_exists():
    users = get_users()
    if not users:
        admin = {'id': 1, 'username': 'admin', 'password': hash_password('admin123'), 'max_bots': 999999, 'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'expiry_date': (datetime.now() + timedelta(days=36500)).strftime('%Y-%m-%d %H:%M:%S'), 'is_admin': True}
        save_users([admin])
        save_bots([]); save_links([]); save_players([])

check_admin_exists()

# ==================== المسارات الأساسية ====================
@app.route('/')
def index():
    if 'user_id' in session: return redirect('/admin' if session.get('is_admin') else '/dashboard')
    return render_file('login.html')

@app.route('/login', methods=['POST'])
def login():
    username = request.form['username'].strip(); password = request.form['password'].strip()
    hashed_password = hash_password(password)
    users = get_users()
    user = next((u for u in users if u['username'] == username and u['password'] == hashed_password), None)
    if user:
        session.permanent = True
        session['user_id'] = user['id']; session['username'] = user['username']; session['is_admin'] = user.get('is_admin', False)
        session['last_activity'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        log_activity(user['id'], user['username'], 'تسجيل الدخول', 'تم تسجيل الدخول بنجاح')
        return redirect('/admin' if user.get('is_admin') else '/dashboard')
    return render_file('login.html', error='خطأ في اسم المستخدم أو كلمة المرور')

@app.route('/logout')
def logout():
    if 'user_id' in session: log_activity(session['user_id'], session['username'], 'تسجيل الخروج', 'تم تسجيل الخروج')
    session.clear(); return redirect('/')

@app.route('/dashboard')
@login_required
def dashboard():
    if session.get('is_admin'): return redirect('/admin')
    user_id = session['user_id']; users = get_users()
    user = next((u for u in users if u['id'] == user_id), None)
    if not user: session.clear(); return redirect('/')
    bots = [b for b in get_bots() if b['user_id'] == user_id]
    return render_file('dashboard.html', user=user, bots=bots, links=get_links())

@app.route('/admin')
@login_required
def admin():
    if not session.get('is_admin'): return redirect('/')
    return render_file('admin.html', users=get_users(), bots=get_bots(), links=get_links(), now=datetime.now())

@app.route('/admin/maintenance', methods=['POST'])
@login_required
def admin_maintenance():
    if not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    data = request.json; settings = get_settings()
    settings['maintenance'] = bool(data.get('maintenance', False))
    settings['maintenance_message'] = data.get('maintenance_message', 'الموقع في صيانة')
    until = data.get('maintenance_until', '').strip()
    settings['maintenance_until'] = until if until else None
    save_settings(settings)
    log_activity(session['user_id'], session['username'], 'وضع الصيانة', f"تم {'تفعيل' if settings['maintenance'] else 'تعطيل'} وضع الصيانة")
    return jsonify({'success': True, 'message': '✅ تم حفظ إعدادات الصيانة'})

@app.route('/admin/maintenance/status', methods=['GET'])
@login_required
def admin_maintenance_status():
    if not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    return jsonify({'success': True, 'settings': get_settings()})

@app.route('/admin/user/<int:user_id>/bots', methods=['GET'])
@login_required
def admin_user_bots_api(user_id):
    """يرجع بوتات المستخدم كـ JSON (للمودال)"""
    if not session.get('is_admin'):
        return jsonify({'success': False, 'error': 'Unauthorized'})
    
    users = get_users()
    user = next((u for u in users if u['id'] == user_id), None)
    if not user:
        return jsonify({'success': False, 'error': 'المستخدم غير موجود'})
    
    user_bots = [b for b in get_bots() if b['user_id'] == user_id]
    
    return jsonify({
        'success': True,
        'username': user['username'],
        'count': len(user_bots),
        'bots': user_bots
    })

# ==================== Health Checks ====================
@app.route('/health/dependencies')
@login_required
def health_dependencies():
    return jsonify({
        'friend_service': '✅' if friend_service is not None else '❌ MISSING',
        'account_generator': '✅' if account_generator is not None else '❌ MISSING',
        'jwt_service': '✅' if jwt_service is not None else '❌ MISSING',
        'jwt_get_token_sync': '✅' if (jwt_service and hasattr(jwt_service, 'get_token_sync')) else '❌ MISSING',
    })

@app.route('/health/jwt')
@login_required
def health_jwt():
    try:
        if jwt_service is None:
            return jsonify({'status': 'error', 'message': 'jwt_service غير مستورد'}), 500
        return jsonify({'status': 'ok', **jwt_service.get_cache_info()})
    except Exception as e:
        return jsonify({'status': 'error', 'message': str(e)}), 500

# ==================== إدارة المستخدمين ====================
@app.route('/create_user', methods=['POST'])
@login_required
def create_user():
    if not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    data = request.json; users = get_users()
    username = data.get('username'); password = data.get('password')
    days = data.get('days'); max_bots = data.get('max_bots')
    if not username or not password: return jsonify({'success': False, 'error': 'اسم المستخدم وكلمة المرور مطلوبان'})
    if days is None: days = 30
    if max_bots is None: max_bots = 5
    try:
        days = int(days); max_bots = int(max_bots)
    except (ValueError, TypeError):
        return jsonify({'success': False, 'error': 'قيم غير صالحة'})
    for u in users:
        if u['username'] == username: return jsonify({'success': False, 'error': 'اسم المستخدم موجود'})
    new_id = max([u['id'] for u in users], default=0) + 1
    user = {
        'id': new_id, 'username': username, 'password': hash_password(password),
        'max_bots': max_bots,
        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'expiry_date': (datetime.now() + timedelta(days=days)).strftime('%Y-%m-%d %H:%M:%S'),
        'is_admin': False
    }
    users.append(user); save_users(users)
    user_folder = os.path.join(USERS_STORAGE, f"user_{new_id}_{username}")
    os.makedirs(user_folder, exist_ok=True); os.makedirs(os.path.join(user_folder, 'bots'), exist_ok=True)
    log_activity(session['user_id'], session['username'], 'إنشاء مستخدم', f'تم إنشاء المستخدم {username}')
    return jsonify({'success': True})

@app.route('/edit_user/<int:user_id>', methods=['POST'])
@login_required
def edit_user(user_id):
    if not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    data = request.json; users = get_users()
    user_index = next((i for i, u in enumerate(users) if u['id'] == user_id), None)
    if user_index is None: return jsonify({'success': False, 'error': 'المستخدم غير موجود'})
    if users[user_index].get('is_admin'): return jsonify({'success': False, 'error': 'لا يمكن تعديل الأدمن'})
    if 'username' in data and data['username']:
        for u in users:
            if u['id'] != user_id and u['username'] == data['username']: return jsonify({'success': False, 'error': 'اسم موجود'})
        users[user_index]['username'] = data['username']
    if 'password' in data and data['password']: users[user_index]['password'] = hash_password(data['password'])
    if 'days' in data and data['days']: users[user_index]['expiry_date'] = (datetime.now() + timedelta(days=int(data['days']))).strftime('%Y-%m-%d %H:%M:%S')
    if 'max_bots' in data and data['max_bots']: users[user_index]['max_bots'] = int(data['max_bots'])
    save_users(users)
    log_activity(session['user_id'], session['username'], 'تعديل مستخدم', f'تم تعديل المستخدم {data.get("username", user_id)}')
    return jsonify({'success': True})

@app.route('/delete_user/<int:user_id>', methods=['POST'])
@login_required
def delete_user(user_id):
    if not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user_to_delete = next((u for u in users if u['id'] == user_id), None)
    if user_to_delete and user_to_delete.get('is_admin'): return jsonify({'success': False, 'error': 'لا يمكن حذف الأدمن'})
    if user_to_delete:
        user_folder = os.path.join(USERS_STORAGE, f"user_{user_id}_{user_to_delete['username']}")
        if os.path.exists(user_folder): shutil.rmtree(user_folder)
    bots = [b for b in get_bots() if b['user_id'] != user_id]; save_bots(bots)
    users = [u for u in users if u['id'] != user_id]; save_users(users)
    log_activity(session['user_id'], session['username'], 'حذف مستخدم', f'تم حذف المستخدم {user_to_delete.get("username") if user_to_delete else user_id}')
    return jsonify({'success': True})

@app.route('/get_user/<int:user_id>', methods=['GET'])
@login_required
def get_user(user_id):
    if not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == user_id), None)
    if not user: return jsonify({'success': False, 'error': 'غير موجود'})
    return jsonify({'id': user['id'], 'username': user['username'], 'max_bots': user['max_bots'], 'expiry_date': user['expiry_date'], 'is_admin': user.get('is_admin', False)})

# ==================== إدارة البوتات ====================
@app.route('/create_bot')
@login_required
def create_bot_page():
    if session.get('is_admin'): return redirect('/')
    users = get_users()
    user = next((u for u in users if u['id'] == session['user_id']), None)
    if not user: return redirect('/')
    bots_count = len([b for b in get_bots() if b['user_id'] == user['id']])
    return render_file('create_bot.html', user=user, bots_count=bots_count)

@app.route('/create_bot', methods=['POST'])
@login_required
def create_bot():
    data = request.json
    user_id = session['user_id']
    users = get_users()
    user = next((u for u in users if u['id'] == user_id), None)
    if not user: return jsonify({'success': False, 'error': 'User not found'})
    user_bots = len([b for b in get_bots() if b['user_id'] == user_id])
    if user_bots >= user['max_bots']: return jsonify({'success': False, 'error': '❌ وصلت للحد الأقصى'})
    bot_name = data.get('bot_name', '').strip()
    welcome_text = data.get('bio', '').strip()
    if not bot_name: return jsonify({'success': False, 'error': 'الرجاء إدخال اسم البوت'})
    if len(bot_name) > MAX_BOT_NAME_LENGTH: return jsonify({'success': False, 'error': f'❌ اسم البوت يجب أن يكون {MAX_BOT_NAME_LENGTH} حرفاً أو أقل'})
    if not account_generator: return jsonify({'success': False, 'error': '❌ ملف account_generator.py غير موجود'})
    api_result = account_generator.generate_account(bot_name, "")
    if not api_result.get('success'): return jsonify({'success': False, 'error': f'❌ {api_result.get("error", "فشل غير معروف")}'})
    bot_uid = api_result['uid']; bot_password = api_result['password']
    user_folder = os.path.join(USERS_STORAGE, f"user_{user_id}_{user['username']}")
    bots_folder = os.path.join(user_folder, 'bots')
    bot_path = os.path.join(bots_folder, str(bot_uid))
    if os.path.exists(bot_path): return jsonify({'success': False, 'error': '❌ هذا الأيدي مستخدم'})
    if not os.path.exists(SORC_SOURCE_DIR): return jsonify({'success': False, 'error': '❌ مجلد SORC غير موجود'})
    if not copy_entire_folder(SORC_SOURCE_DIR, bot_path): return jsonify({'success': False, 'error': '❌ فشل النسخ'})
    update_config_file(bot_path, bot_uid, bot_password, bot_name, bot_name, '9230844760')
    create_acces_file(bot_path, bot_uid, bot_password, 'ME')
    if welcome_text:
        config_path = os.path.join(bot_path, 'config.json')
        try:
            config = {}
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
            config['welcome_text'] = welcome_text
            with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        except: pass
    bots = get_bots()
    new_bot = {'id': len(bots) + 1, 'user_id': user_id, 'uid': str(bot_uid), 'password': bot_password, 'name': bot_name, 'display_name': bot_name, 'status': 'stopped', 'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'pid': None, 'region': 'ME', 'admin_uid': '9230844760', 'player_name': bot_name, 'clan_id': 'N/A', 'last_modified': None}
    bots.append(new_bot); save_bots(bots)
    log_activity(user_id, session['username'], 'إنشاء بوت', f'تم إنشاء البوت {bot_name} (UID: {bot_uid})')
    return jsonify({'success': True, 'bot': new_bot, 'message': f'✅ تم إنشاء البوت: {bot_name}'})

@app.route('/bot/<int:bot_id>')
@login_required
def bot_details(bot_id):
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return redirect('/dashboard')
    users = get_users(); owner = next((u for u in users if u['id'] == bot['user_id']), None)
    if owner:
        expiry = datetime.strptime(owner['expiry_date'], '%Y-%m-%d %H:%M:%S'); remaining = expiry - datetime.now()
        if remaining.total_seconds() > 0: sub_days = remaining.days; sub_hours = remaining.seconds // 3600; sub_minutes = (remaining.seconds % 3600) // 60; sub_seconds = remaining.seconds % 60
        else: sub_days = sub_hours = sub_minutes = sub_seconds = 0
    else: sub_days = sub_hours = sub_minutes = sub_seconds = 0
    players = [p for p in get_players() if p['bot_uid'] == bot['uid']]
    for player in players:
        expiry = datetime.strptime(player['expiry_date'], '%Y-%m-%d %H:%M:%S'); remaining = expiry - datetime.now()
        player['remaining_days'] = remaining.days if remaining.total_seconds() > 0 else 0
        player['remaining_hours'] = (remaining.seconds // 3600) if remaining.total_seconds() > 0 else 0
    help_text = DEFAULT_HELP_TEXT
    welcome_text = ""
    bio_text = ""
    bot_settings = {}
    commands_status = {}
    if owner:
        bot_path = os.path.join(USERS_STORAGE, f"user_{owner['id']}_{owner['username']}", 'bots', bot['uid'])
        config_path = os.path.join(bot_path, 'config.json')
        try:
            if os.path.exists(config_path):
                with open(config_path, 'r', encoding='utf-8') as f: cfg = json.load(f)
                if cfg.get('help_text'): help_text = cfg['help_text']
                welcome_text = cfg.get('welcome_text', '')
                bio_text = cfg.get('bio_text', '')
                bot_settings = cfg.get('settings', {})
                commands_status = cfg.get('commands_status', {})
        except: pass
    bot['settings'] = bot_settings
    bot['commands_status'] = commands_status
    return render_file('bot_details.html', bot=bot, players=players,
                       sub_days=sub_days, sub_hours=sub_hours,
                       sub_minutes=sub_minutes, sub_seconds=sub_seconds,
                       help_text=help_text, welcome_text=welcome_text, bio_text=bio_text)

@app.route('/bot_action', methods=['POST'])
@login_required
def bot_action():
    data = request.json; bot_id, action = data['bot_id'], data['action']
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    lock_file = os.path.join(bot_path, 'bot.lock'); log_path = os.path.join(bot_path, 'bot.log')
    if not os.path.exists(os.path.join(bot_path, 'main.py')): return jsonify({'success': False, 'error': 'ملف main.py غير موجود'})

    if action == 'start':
        if os.path.exists(lock_file):
            try:
                with open(lock_file, 'r') as f: old_pid = int(f.read().strip())
                if psutil.pid_exists(old_pid):
                    bot['status'], bot['pid'] = 'running', old_pid; save_bots(bots)
                    return jsonify({'success': True, 'status': 'running', 'message': '✅ البوت يعمل بالفعل'})
                else: os.remove(lock_file)
            except: pass
        try:
            with open(log_path, 'w', encoding='utf-8') as f: f.write("")
            with open(log_path, 'a', encoding='utf-8') as log_file:
                process = subprocess.Popen([sys.executable, 'main.py'], cwd=bot_path, stdout=log_file, stderr=log_file, start_new_session=True)
            time.sleep(5)
            if os.path.exists(lock_file):
                try:
                    with open(lock_file, 'r') as f: pid = int(f.read().strip())
                    bot['status'], bot['pid'] = 'running', pid; message = '✅ تم التشغيل'
                except: bot['status'], bot['pid'] = 'running', process.pid; message = '✅ تم التشغيل (PID مؤقت)'
            elif psutil.pid_exists(process.pid): bot['status'], bot['pid'] = 'running', process.pid; message = '✅ تم التشغيل'
            else: return jsonify({'success': False, 'error': '❌ فشل التشغيل - تحقق من السجل'})
            save_bots(bots); log_activity(session['user_id'], session['username'], 'تشغيل بوت', f'تم تشغيل البوت {bot["name"]}')
            return jsonify({'success': True, 'status': 'running', 'message': message})
        except Exception as e: return jsonify({'success': False, 'error': f'❌ خطأ: {str(e)}'})

    elif action == 'stop':
        pid_to_kill = bot.get('pid')
        if os.path.exists(lock_file):
            try:
                with open(lock_file, 'r') as f: pid_to_kill = int(f.read().strip())
            except: pass
        if pid_to_kill:
            try:
                parent = psutil.Process(pid_to_kill)
                for child in parent.children(recursive=True): child.terminate()
                parent.terminate(); psutil.wait_procs([parent], timeout=3); message = '✅ تم الإيقاف'
            except: message = '✅ متوقف'
        else: message = '✅ متوقف'
        if os.path.exists(lock_file):
            try: os.remove(lock_file)
            except: pass
        bot['status'], bot['pid'] = 'stopped', None; save_bots(bots)
        log_activity(session['user_id'], session['username'], 'إيقاف بوت', f'تم إيقاف البوت {bot["name"]}')
        return jsonify({'success': True, 'status': 'stopped', 'message': message})

    elif action == 'restart':
        pid_to_kill = bot.get('pid')
        if os.path.exists(lock_file):
            try:
                with open(lock_file, 'r') as f: pid_to_kill = int(f.read().strip())
            except: pass
        if pid_to_kill:
            try:
                parent = psutil.Process(pid_to_kill)
                for child in parent.children(recursive=True): child.terminate()
                parent.terminate(); psutil.wait_procs([parent], timeout=3)
            except: pass
        if os.path.exists(lock_file):
            try: os.remove(lock_file)
            except: pass
        try:
            with open(log_path, 'w', encoding='utf-8') as f: f.write("")
            with open(log_path, 'a', encoding='utf-8') as log_file:
                process = subprocess.Popen([sys.executable, 'main.py'], cwd=bot_path, stdout=log_file, stderr=log_file, start_new_session=True)
            time.sleep(5)
            if os.path.exists(lock_file):
                try:
                    with open(lock_file, 'r') as f: pid = int(f.read().strip())
                    bot['status'], bot['pid'] = 'running', pid; message = '✅ تم الإعادة'
                except: bot['status'], bot['pid'] = 'running', process.pid; message = '✅ تم الإعادة'
            elif psutil.pid_exists(process.pid): bot['status'], bot['pid'] = 'running', process.pid; message = '✅ تم الإعادة'
            else: bot['status'], bot['pid'], message = 'stopped', None, '❌ فشل الإعادة'
        except: bot['status'], bot['pid'], message = 'stopped', None, '❌ فشل الإعادة'
        save_bots(bots); log_activity(session['user_id'], session['username'], 'إعادة تشغيل بوت', f'تم إعادة تشغيل البوت {bot["name"]}')
        return jsonify({'success': True, 'status': bot['status'], 'message': message})

@app.route('/delete_bot/<int:bot_id>', methods=['POST'])
@login_required
def delete_bot(bot_id):
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    if bot['pid']:
        try:
            parent = psutil.Process(bot['pid'])
            for child in parent.children(recursive=True): child.terminate()
            parent.terminate()
        except: pass
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    if user:
        bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
        if os.path.exists(bot_path): shutil.rmtree(bot_path)
    players = [p for p in get_players() if p['bot_uid'] != bot['uid']]; save_players(players)
    bots = [b for b in bots if b['id'] != bot_id]; save_bots(bots)
    log_activity(session['user_id'], session['username'], 'حذف بوت', f'تم حذف البوت {bot["name"]}')
    return jsonify({'success': True, 'message': '✅ تم الحذف'})

@app.route('/delete_all_user_bots/<int:user_id>', methods=['POST'])
@login_required
def delete_all_user_bots(user_id):
    if not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    bots = get_bots(); user_bots = [b for b in bots if b['user_id'] == user_id]
    deleted = 0
    for bot in user_bots:
        try:
            if bot.get('pid'):
                try:
                    proc = psutil.Process(bot['pid'])
                    for child in proc.children(recursive=True): child.terminate()
                    proc.terminate()
                except: pass
            users = get_users(); user = next((u for u in users if u['id'] == user_id), None)
            if user:
                bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
                if os.path.exists(bot_path): shutil.rmtree(bot_path)
            deleted += 1
        except: pass
    bots = [b for b in bots if b['user_id'] != user_id]; save_bots(bots)
    players = [p for p in get_players() if not any(b['uid'] == p['bot_uid'] for b in user_bots)]; save_players(players)
    log_activity(session['user_id'], session['username'], 'حذف كل بوتات مستخدم', f'تم حذف {deleted} بوت')
    return jsonify({'success': True, 'deleted': deleted})

@app.route('/api/search_bots', methods=['GET'])
@login_required
def api_search_bots():
    query = request.args.get('q', '').strip().lower()
    status_filter = request.args.get('status', '')
    bots = get_bots()
    if not session.get('is_admin'): bots = [b for b in bots if b['user_id'] == session['user_id']]
    results = []
    for bot in bots:
        if query and query not in bot['name'].lower() and query not in bot['uid']: continue
        if status_filter and bot['status'] != status_filter: continue
        results.append(bot)
    return jsonify({'success': True, 'count': len(results), 'bots': results})

# ==================== إدارة الأصدقاء ====================
@app.route('/add_player', methods=['POST'])
@login_required
def add_player():
    try:
        data = request.json or {}
        bot_id = data.get('bot_id'); player_uid = data.get('player_uid'); duration = data.get('duration')
        if not bot_id or not player_uid or not duration: return jsonify({'success': False, 'error': '❌ بيانات ناقصة'})
        bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
        if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
        if duration.endswith('d'): expiry = datetime.now() + timedelta(days=int(duration[:-1]))
        elif duration.endswith('h'): expiry = datetime.now() + timedelta(hours=int(duration[:-1]))
        else: return jsonify({'success': False, 'error': 'صيغة مدة خاطئة'})
        result = send_friend_request_via_api(bot['uid'], bot['password'], player_uid)
        if result is None: return jsonify({'success': False, 'error': '❌ الخدمة أرجمت None'})
        if not isinstance(result, dict): return jsonify({'success': False, 'error': f'❌ نتيجة غير متوقعة: {type(result)}'})
        if result.get('status') != 'success': return jsonify({'success': False, 'error': result.get('message', '❌ فشل غير معروف')})
        player_info = result.get('player_info') or {}
        players = get_players()
        new_player = {'id': len(players) + 1, 'bot_uid': bot['uid'], 'bot_id': bot_id, 'uid': player_uid, 'name': player_info.get('name', 'غير معروف'), 'level': player_info.get('level', 'N/A'), 'region': player_info.get('region', 'N/A'), 'added_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'expiry_date': expiry.strftime('%Y-%m-%d %H:%M:%S'), 'duration': duration, 'status': 'added'}
        players.append(new_player); save_players(players)
        log_activity(session['user_id'], session['username'], 'إضافة صديق', f'تم إضافة {player_uid} إلى {bot["name"]}')
        return jsonify({'success': True, 'player': new_player, 'message': result.get('message', '✅ تم')})
    except Exception as e:
        import traceback; traceback.print_exc()
        return jsonify({'success': False, 'error': f'❌ {str(e)}'})

@app.route('/remove_player', methods=['POST'])
@login_required
def remove_player():
    player_id = request.json['player_id']; players = get_players()
    player = next((p for p in players if p['id'] == player_id), None)
    if not player: return jsonify({'success': False, 'error': 'غير موجود'})
    bots = get_bots(); bot = next((b for b in bots if b['uid'] == player['bot_uid']), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    result = remove_friend_via_api(bot['uid'], bot['password'], player['uid'])
    if result.get('status') == 'success' or "غير موجود" in result.get('message', '').lower():
        players = [p for p in players if p['id'] != player_id]; save_players(players)
        log_activity(session['user_id'], session['username'], 'حذف صديق', f'تم حذف الصديق {player["uid"]} من البوت {bot["name"]}')
        return jsonify({'success': True, 'message': result.get('message', '✅ تم الحذف')})
    return jsonify({'success': False, 'error': result.get('message', '❌ خطأ')})

# ==================== إدارة الأدمنات ====================
@app.route('/add_admin', methods=['POST'])
@login_required
def add_admin():
    data = request.json; bot_id = int(data.get('bot_id', 0)); admin_uid = str(data.get('admin_uid', '')).strip()
    if not admin_uid or not admin_uid.isdigit(): return jsonify({'success': False, 'error': 'UID غير صالح'})
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    if not user: return jsonify({'success': False, 'error': 'المستخدم غير موجود'})
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    admins_file = os.path.join(bot_path, 'admins.json')
    try:
        admins = []
        if os.path.exists(admins_file):
            with open(admins_file, 'r', encoding='utf-8') as f: admins = json.load(f)
            if not isinstance(admins, list): admins = []
        admins = [str(a) for a in admins]
        if admin_uid in admins: return jsonify({'success': False, 'error': 'هذا الأدمن موجود بالفعل'})
        admins.append(admin_uid)
        with open(admins_file, 'w', encoding='utf-8') as f: json.dump(admins, f, ensure_ascii=False, indent=4)
        log_activity(session['user_id'], session['username'], 'إضافة أدمن', f'تم إضافة {admin_uid} كأدمن للبوت {bot["name"]}')
        return jsonify({'success': True, 'message': f'✅ تم إضافة {admin_uid}', 'admins': admins})
    except Exception as e: return jsonify({'success': False, 'error': f'خطأ: {str(e)}'})

@app.route('/remove_admin', methods=['POST'])
@login_required
def remove_admin():
    data = request.json; bot_id = int(data.get('bot_id', 0)); admin_uid = str(data.get('admin_uid', '')).strip()
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    if not user: return jsonify({'success': False, 'error': 'المستخدم غير موجود'})
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    admins_file = os.path.join(bot_path, 'admins.json')
    try:
        if not os.path.exists(admins_file): return jsonify({'success': False, 'error': 'لا يوجد ملف أدمنات'})
        with open(admins_file, 'r', encoding='utf-8') as f: admins = json.load(f)
        if not isinstance(admins, list): return jsonify({'success': False, 'error': 'ملف غير صالح'})
        admins = [str(a) for a in admins]
        if admin_uid not in admins: return jsonify({'success': False, 'error': 'هذا الأدمن غير موجود'})
        admins.remove(admin_uid)
        with open(admins_file, 'w', encoding='utf-8') as f: json.dump(admins, f, ensure_ascii=False, indent=4)
        log_activity(session['user_id'], session['username'], 'حذف أدمن', f'تم حذف {admin_uid} من أدمنات البوت {bot["name"]}')
        return jsonify({'success': True, 'message': f'✅ تم حذف {admin_uid}', 'admins': admins})
    except Exception as e: return jsonify({'success': False, 'error': f'خطأ: {str(e)}'})

@app.route('/get_admins/<int:bot_id>', methods=['GET'])
@login_required
def get_admins(bot_id):
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    if not user: return jsonify({'success': False, 'error': 'المستخدم غير موجود'})
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    admins_file = os.path.join(bot_path, 'admins.json')
    try:
        admins = []
        if os.path.exists(admins_file):
            with open(admins_file, 'r', encoding='utf-8') as f: admins = json.load(f)
            if not isinstance(admins, list): admins = []
        return jsonify({'success': True, 'admins': [str(a) for a in admins]})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

# ==================== إعدادات البوت ====================
@app.route('/save_commands', methods=['POST'])
@login_required
def save_commands():
    data = request.json; bot_id = int(data.get('bot_id', 0)); commands = data.get('commands', {})
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        if 'settings' not in config: config['settings'] = {}
        for k, v in commands.items(): config['settings'][k] = v
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        log_activity(session['user_id'], session['username'], 'تعديل الأوامر', f'تم حفظ الأوامر للبوت {bot["name"]}')
        return jsonify({'success': True, 'message': '✅ تم حفظ الأوامر'})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/save_welcome_text', methods=['POST'])
@login_required
def save_welcome_text():
    data = request.json; bot_id = int(data.get('bot_id', 0)); welcome_text = data.get('welcome_text', '').strip()
    if not welcome_text: return jsonify({'success': False, 'error': 'الرسالة فارغة'})
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot: return jsonify({'success': False, 'error': 'البوت غير موجود'})
    if bot['user_id'] != session['user_id'] and not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        config['welcome_text'] = welcome_text
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        log_activity(session['user_id'], session['username'], 'تعديل الترحيب', f'تم حفظ الترحيب للبوت {bot["name"]}')
        return jsonify({'success': True, 'message': '✅ تم حفظ الرسالة'})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/save_admin_message', methods=['POST'])
@login_required
def save_admin_message():
    data = request.json; bot_id = int(data.get('bot_id', 0)); admin_message = data.get('admin_message', '').strip()
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        if 'settings' not in config: config['settings'] = {}
        config['settings']['admin_message'] = admin_message
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        log_activity(session['user_id'], session['username'], 'تعديل رسالة الأدمن', f'تم حفظ رسالة الأدمن للبوت {bot["name"]}')
        return jsonify({'success': True, 'message': '✅ تم حفظ الرسالة'})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/save_bio_text', methods=['POST'])
@login_required
def save_bio_text():
    data = request.json
    bot_id = int(data.get('bot_id', 0))
    bio_text = data.get('bio_text', '').strip()
    if len(bio_text) > 100: return jsonify({'success': False, 'error': 'البايو طويل (الحد 100 حرف)'})
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        config['bio_text'] = bio_text
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        log_activity(session['user_id'], session['username'], 'حفظ البايو', f'تم حفظ البايو للبوت {bot["name"]}')
        return jsonify({'success': True, 'message': '✅ تم الحفظ'})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/toggle_auto_accept', methods=['POST'])
@login_required
def toggle_auto_accept():
    data = request.json; bot_id = int(data.get('bot_id', 0)); enabled = bool(data.get('enabled', False))
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        config['auto_accept_invites'] = enabled
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        log_activity(session['user_id'], session['username'], 'تغيير قبول الدعوات', f'تم {"تفعيل" if enabled else "تعطيل"} قبول الدعوات للبوت {bot["name"]}')
        return jsonify({'success': True, 'message': f'✅ تم {"التفعيل" if enabled else "التعطيل"}'})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/toggle_command', methods=['POST'])
@login_required
def toggle_command():
    data = request.json; bot_id = data.get('bot_id'); command_key = data.get('command'); status = data.get('status')
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        if 'commands_status' not in config: config['commands_status'] = {}
        config['commands_status'][command_key] = status
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
        if 'commands_status' not in bot: bot['commands_status'] = {}
        bot['commands_status'][command_key] = status
        save_bots(bots)
        log_activity(session['user_id'], session['username'], 'تغيير حالة أمر', f'تم {"تفعيل" if status else "تعطيل"} الأمر {command_key}')
        return jsonify({'success': True})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/update_bio_me', methods=['POST'])
@login_required
def update_bio_me():
    data = request.json; bot_id = int(data.get('bot_id', 0)); bio_text = data.get('bio_text', '').strip()
    if not bio_text: return jsonify({'success': False, 'error': 'البايو فارغ'})
    if len(bio_text) > 100: return jsonify({'success': False, 'error': 'البايو طويل (الحد 100 حرف)'})
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot: return jsonify({'success': False, 'error': 'البوت غير موجود'})
    if bot['user_id'] != session['user_id'] and not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    bot_region = (bot.get('region') or 'ME').upper()
    if bot_region != 'ME': return jsonify({'success': False, 'error': f'تعمل فقط على ME (بوتك في {bot_region})'})
    try:
        token = get_jwt_from_service(bot['uid'], bot['password'])
        if not token: return jsonify({'success': False, 'error': 'فشل جلب التوكن'})
    except Exception as e: return jsonify({'success': False, 'error': f'خطأ في التوكن: {str(e)}'})
    result = update_bio_live(token, 'ME', bio_text)
    if result.get('success'):
        log_activity(session['user_id'], session['username'], 'تغيير البايو', f'تم تغيير بايو {bot["name"]} إلى: {bio_text[:30]}')
        return jsonify(result)
    return jsonify(result)

@app.route('/activate_emote', methods=['POST'])
@login_required
def activate_emote():
    data = request.json; bot_id = int(data.get('bot_id', 0))
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot: return jsonify({'success': False, 'error': 'البوت غير موجود'})
    if bot['user_id'] != session['user_id'] and not session.get('is_admin'): return jsonify({'success': False, 'error': 'Unauthorized'})
    try:
        token = get_jwt_from_service(bot['uid'], bot['password'])
        if not token: return jsonify({'success': False, 'error': 'فشل جلب التوكن'})
    except Exception as e: return jsonify({'success': False, 'error': f'خطأ في التوكن: {str(e)}'})
    bot_region = (bot.get('region') or 'ME').upper()
    region_url = BIO_REGION_URLS.get(bot_region, BIO_REGION_URLS['ME'])
    base_url = region_url.replace('/UpdateSocialBasicInfo', '')
    success = choose_emote(token, base_url, "OB55")
    if success:
        log_activity(session['user_id'], session['username'], 'تفعيل رقصة', f'تم تفعيل الرقصة للبوت {bot["name"]}')
        return jsonify({'success': True, 'message': '✅ تم تفعيل الرقصة'})
    else:
        return jsonify({'success': False, 'error': '❌ فشل تفعيل الرقصة'})

@app.route('/edit_bot/<int:bot_id>', methods=['POST'])
@login_required
def edit_bot(bot_id):
    data = request.json; bots = get_bots()
    bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    new_uid = data.get('uid', bot['uid']); new_password = data.get('password', bot['password']); new_bot_name = data.get('bot_name', bot['name']); new_display_name = data.get('display_name', bot['display_name']); new_admin_uid = data.get('admin_uid', bot.get('admin_uid', '9230844760'))
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        config['account'] = config.get('account', {}); config['account']['uid'] = new_uid; config['account']['password'] = new_password
        config['bot'] = config.get('bot', {}); config['bot']['name'] = new_bot_name; config['bot']['display_name'] = new_display_name; config['bot']['admin_uid'] = new_admin_uid
        with open(config_path, 'w', encoding='utf-8') as f: json.dump(config, f, ensure_ascii=False, indent=4)
    except Exception as e: return jsonify({'success': False, 'error': f'فشل: {str(e)}'})
    create_acces_file(bot_path, new_uid, new_password, bot.get('region', 'ME'))
    bot['uid'] = new_uid; bot['password'] = new_password; bot['name'] = new_bot_name; bot['display_name'] = new_display_name; bot['admin_uid'] = new_admin_uid; bot['last_modified'] = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    save_bots(bots)
    log_activity(session['user_id'], session['username'], 'تعديل بوت', f'تم تحديث بيانات البوت {new_bot_name}')
    return jsonify({'success': True, 'message': '✅ تم التحديث'})

# ==================== إحصائيات متقدمة ====================
@app.route('/api/advanced_stats/<int:bot_id>', methods=['GET'])
@login_required
def api_advanced_stats(bot_id):
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    friends_count = len([p for p in get_players() if p['bot_uid'] == bot['uid']])
    uptime_str = "متوقف"
    if bot['status'] == 'running' and bot.get('pid'):
        try:
            proc = psutil.Process(bot['pid'])
            uptime_sec = time.time() - proc.create_time()
            hours = int(uptime_sec // 3600); minutes = int((uptime_sec % 3600) // 60)
            uptime_str = f"{hours}س {minutes}د"
        except: uptime_str = "غير معروف"
    cpu_percent = 0; ram_mb = 0
    if bot['status'] == 'running' and bot.get('pid'):
        try:
            proc = psutil.Process(bot['pid'])
            cpu_percent = proc.cpu_percent(interval=0.1)
            ram_mb = round(proc.memory_info().rss / 1024 / 1024, 2)
        except: pass
    return jsonify({'success': True, 'friends_count': friends_count, 'uptime': uptime_str, 'cpu_percent': cpu_percent, 'ram_mb': ram_mb, 'status': bot['status']})

@app.route('/api/bot_logs/<int:bot_id>', methods=['GET'])
@login_required
def api_bot_logs(bot_id):
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    log_path = os.path.join(bot_path, 'bot.log')
    if not os.path.exists(log_path): return jsonify({'success': True, 'logs': 'لا توجد سجلات'})
    try:
        with open(log_path, 'r', encoding='utf-8', errors='ignore') as f: lines = f.readlines()[-100:]
        return jsonify({'success': True, 'logs': ''.join(lines)})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/api/active_tasks/<int:bot_id>', methods=['GET'])
@login_required
def api_active_tasks(bot_id):
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return jsonify({'success': False, 'error': 'Unauthorized'})
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    config_path = os.path.join(bot_path, 'config.json')
    try:
        config = {}
        if os.path.exists(config_path):
            with open(config_path, 'r', encoding='utf-8') as f: config = json.load(f)
        active_tasks = config.get('active_tasks', {})
        return jsonify({'success': True, 'tasks': active_tasks})
    except Exception as e: return jsonify({'success': False, 'error': str(e)})

@app.route('/bot_logs/<int:bot_id>')
@login_required
def bot_logs(bot_id):
    bots = get_bots(); bot = next((b for b in bots if b['id'] == bot_id), None)
    if not bot or (bot['user_id'] != session['user_id'] and not session.get('is_admin')): return redirect('/dashboard')
    users = get_users(); user = next((u for u in users if u['id'] == bot['user_id']), None)
    bot_path = os.path.join(USERS_STORAGE, f"user_{user['id']}_{user['username']}", 'bots', bot['uid'])
    log_path = os.path.join(bot_path, 'bot.log')
    logs = ""
    if os.path.exists(log_path):
        try:
            with open(log_path, 'r', encoding='utf-8') as f: logs = f.read()
        except Exception as e: logs = f"خطأ في قراءة الملف: {e}"
    else: logs = "لا توجد سجلات حتى الآن."
    return render_file('bot_logs.html', bot=bot, logs=logs)

if __name__ == '__main__':
    import socket
    
    def get_local_ip():
        """جلب IP الكمبيوتر على الشبكة"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(('8.8.8.8', 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except:
            return '127.0.0.1'
    
    def is_port_free(port):
        """فحص إذا كان المنفذ فارغاً"""
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(('0.0.0.0', port))
                return True
            except OSError:
                return False
    
    # ═══ إيجاد منفذ فارغ تلقائياً ═══
    port = 8000
    original_port = 8000
    max_attempts = 100
    
    for i in range(max_attempts):
        if is_port_free(port):
            break
        port += 1
    
    if port != original_port:
        print(f"⚠️ المنفذ {original_port} مشغول — استخدام المنفذ {port} بدلاً منه")
    
    local_ip = get_local_ip()
    
    print("=" * 60)
    print("🚀 بدء تشغيل KEEDA Control Panel")
    print("=" * 60)
    print(f"🔗 محلي  : http://127.0.0.1:{port}")
    print(f"🌐 شبكة  : http://{local_ip}:{port}")
    print(f"📱 هاتف  : http://{local_ip}:{port} (من أي هاتف على نفس Wi-Fi)")
    print("=" * 60)
    print(f"💡 لتغيير المنفذ، اضبط PORT في البيئة أو عدّل الكود")
    print("=" * 60)
    
    app.run(host='0.0.0.0', port=port, debug=False, threaded=True, use_reloader=False)