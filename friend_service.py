#!/usr/bin/env python3
# friend_service.py - خدمة إدارة الأصدقاء

import requests
import json
import time
import os
import urllib3
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ==================== مفاتيح التشفير ====================
ENCRYPTION_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
ENCRYPTION_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

def encrypt_packet(plain_text, key=ENCRYPTION_KEY, iv=ENCRYPTION_IV):
    plain_text_bytes = bytes.fromhex(plain_text)
    cipher = AES.new(key, AES.MODE_CBC, iv)
    return cipher.encrypt(pad(plain_text_bytes, AES.block_size)).hex()

def Encrypt_ID(number):
    number = int(number)
    encoded_bytes = []
    while True:
        byte = number & 0x7F
        number >>= 7
        if number:
            byte |= 0x80
        encoded_bytes.append(byte)
        if not number:
            break
    return bytes(encoded_bytes).hex()

def encrypt_api(plain_text):
    return encrypt_packet(plain_text, ENCRYPTION_KEY, ENCRYPTION_IV)

def get_player_info(uid):
    try:
        res = requests.get(f"https://nirob-x-info.vercel.app/info?uid={uid}", timeout=10, verify=False)
        if res.status_code == 200:
            data = res.json()
            if "AccountInfo" in data:
                info = data["AccountInfo"]
                return (info.get("AccountName", "غير معروف"),
                        info.get("AccountRegion", "N/A"),
                        info.get("AccountLevel", "N/A"))
        return "غير معروف", "N/A", "N/A"
    except Exception:
        return "غير معروف", "N/A", "N/A"

def send_friend_request(token, player_id):
    try:
        enc_id = Encrypt_ID(player_id)
        payload = f"08a7c4839f1e10{enc_id}1801"
        encrypted_payload = encrypt_packet(payload)
        url = "https://clientbp.ppmainecoonghj.com/RequestAddingFriend"
        headers = {
            "Authorization": f"Bearer {token}",
            "X-Unity-Version": "1.132.1", "X-GA": "v1 1", "ReleaseVersion": "OB55",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Connection": "Keep-Alive", "Accept-Encoding": "gzip"
        }
        r = requests.post(url, headers=headers, data=bytes.fromhex(encrypted_payload), timeout=15, verify=False)
        if r.status_code == 200:
            if "BR_FRIEND_NOT_SAME_REGION" in r.text:
                return False, "منطقة مختلفة"
            return True, "تم إرسال طلب الصداقة"
        elif r.status_code == 400:
            if "BR_FRIEND_NOT_SAME_REGION" in r.text:
                return False, "منطقة مختلفة"
            return False, "خطأ في الطلب"
        elif r.status_code == 401:
            return False, "التوكن غير صالح"
        elif r.status_code == 404:
            return False, "اللاعب غير موجود"
        return False, f"فشل. كود: {r.status_code}"
    except Exception as e:
        return False, f"خطأ: {str(e)}"

def remove_friend(token, player_id):
    try:
        enc_id = Encrypt_ID(player_id)
        payload = f"08a7c4839f1e10{enc_id}1802"
        encrypted_payload = encrypt_packet(payload)
        url = "https://clientbp.ppmainecoonghj.com/RemoveFriend"
        headers = {
            "Authorization": f"Bearer {token}",
            "X-Unity-Version": "1.132.1", "X-GA": "v1 1", "ReleaseVersion": "OB55",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "UnityPlayer/2018.4.12f1 (UnityWebRequest/1.0, libcurl/8.5.0-DEV)",
            "Connection": "Keep-Alive", "Accept-Encoding": "gzip"
        }
        r = requests.post(url, headers=headers, data=bytes.fromhex(encrypted_payload), timeout=15, verify=False)
        if r.status_code == 200:
            return True, "تم الحذف بنجاح"
        elif r.status_code == 401:
            return False, "التوكن غير صالح"
        elif r.status_code == 400:
            return False, "خطأ في الحمولة"
        elif r.status_code == 404:
            return False, "اللاعب غير موجود في الأصدقاء"
        return False, f"فشل. كود: {r.status_code}"
    except Exception as e:
        return False, f"خطأ: {str(e)}"