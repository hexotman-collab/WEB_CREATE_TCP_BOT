# ===============================================================
# xC4_Unified.py — الملف الموحد (دمج 3 أكواد + إصلاحات)
# ===============================================================

import requests, json, binascii, time, urllib3, base64, datetime, re, socket, threading, random, os, sys, asyncio, jwt, pickle, psutil
from protobuf_decoder.protobuf_decoder import Parser
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from datetime import datetime
from google.protobuf.timestamp_pb2 import Timestamp
from concurrent.futures import ThreadPoolExecutor
from threading import Thread

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ═══════════════════════════════════════════════════════════════
# 1. الإعدادات الأساسية (Keys & IV)
# ═══════════════════════════════════════════════════════════════
Key = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
Iv  = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])

# ═══════════════════════════════════════════════════════════════
# 2. دوال التشفير (AES) — (من الكود 1)
# ═══════════════════════════════════════════════════════════════
async def EnC_AEs(HeX):
    cipher = AES.new(Key, AES.MODE_CBC, Iv)
    return cipher.encrypt(pad(bytes.fromhex(HeX), AES.block_size)).hex()

async def DEc_AEs(HeX):
    cipher = AES.new(Key, AES.MODE_CBC, Iv)
    return unpad(cipher.decrypt(bytes.fromhex(HeX)), AES.block_size).hex()

async def EnC_PacKeT(HeX, K, V):
    return AES.new(K, AES.MODE_CBC, V).encrypt(pad(bytes.fromhex(HeX), 16)).hex()

async def DEc_PacKeT(HeX, K, V):
    return unpad(AES.new(K, AES.MODE_CBC, V).decrypt(bytes.fromhex(HeX)), 16).hex()

# ═══════════════════════════════════════════════════════════════
# 3. دوال الـ Protobuf — (تم توحيدها من الكود 1 و 3)
# ═══════════════════════════════════════════════════════════════
async def EnC_Uid(H, Tp):
    e, H = [], int(H)
    while H:
        e.append((H & 0x7F) | (0x80 if H > 0x7F else 0))
        H >>= 7
    return bytes(e).hex() if Tp == 'Uid' else None

async def EnC_Vr(N):
    if N < 0: raise ValueError("Negative varint not allowed")
    H = []
    while True:
        BesTo = N & 0x7F
        N >>= 7
        if N: BesTo |= 0x80
        H.append(BesTo)
        if not N: break
    return bytes(H)

def DEc_Uid(H):
    n = s = 0
    for b in bytes.fromhex(H):
        n |= (b & 0x7F) << s
        if not b & 0x80: break
        s += 7
    return n

async def CrEaTe_VarianT(field_number, value):
    field_header = (field_number << 3) | 0
    return await EnC_Vr(field_header) + await EnC_Vr(value)

async def CrEaTe_LenGTh(field_number, value):
    field_header = (field_number << 3) | 2
    encoded_value = value.encode() if isinstance(value, str) else value
    return await EnC_Vr(field_header) + await EnC_Vr(len(encoded_value)) + encoded_value

async def CrEaTe_ProTo(fields):
    packet = bytearray()
    for field, value in fields.items():
        if isinstance(value, dict):
            nested_packet = await CrEaTe_ProTo(value)
            packet.extend(await CrEaTe_LenGTh(field, nested_packet))
        elif isinstance(value, int):
            packet.extend(await CrEaTe_VarianT(field, value))
        elif isinstance(value, (str, bytes)):
            packet.extend(await CrEaTe_LenGTh(field, value))
    return packet

async def DecodE_HeX(H):
    R = hex(H)
    F = str(R)[2:]
    return "0" + F if len(F) == 1 else F

async def Fix_PackEt(parsed_results):
    result_dict = {}
    for result in parsed_results:
        field_data = {'wire_type': result.wire_type}
        if result.wire_type in ("varint", "string", "bytes"):
            field_data['data'] = result.data
        elif result.wire_type == 'length_delimited':
            field_data["data"] = await Fix_PackEt(result.data.results)
        result_dict[result.field] = field_data
    return result_dict

async def DeCode_PackEt(input_text):
    try:
        parsed_results = Parser().parse(input_text)
        parsed_results_dict = await Fix_PackEt(parsed_results)
        return json.dumps(parsed_results_dict)
    except Exception as e:
        print(f"error {e}")
        return None

# ═══════════════════════════════════════════════════════════════
# 4. دوال مساعدة (Utility) — (تم دمجها من الكود 1 و 2 و 3)
# ═══════════════════════════════════════════════════════════════
def xMsGFixinG(n):
    return '🗿'.join(str(n)[i:i + 3] for i in range(0, len(str(n)), 3))

async def Ua():
    versions = ['4.0.18P6', '4.0.19P7', '4.0.20P1', '4.1.0P3', '4.1.5P2', '4.2.1P8',
                '4.2.3P1', '5.0.1B2', '5.0.2P4', '5.1.0P1', '5.2.0B1', '5.2.5P3',
                '5.3.0B1', '5.3.2P2', '5.4.0P1', '5.4.3B2', '5.5.0P1', '5.5.2P3']
    models = ['SM-A125F', 'SM-A225F', 'SM-A325M', 'SM-A515F', 'SM-A725F', 'SM-M215F', 'SM-M325FV',
              'Redmi 9A', 'Redmi 9C', 'POCO M3', 'POCO M4 Pro', 'RMX2185', 'RMX3085',
              'moto g(9) play', 'CPH2239', 'V2027', 'OnePlus Nord', 'ASUS_Z01QD']
    android_versions = ['9', '10', '11', '12', '13', '14']
    languages = ['en-US', 'es-MX', 'pt-BR', 'id-ID', 'ru-RU', 'hi-IN']
    countries = ['USA', 'MEX', 'BRA', 'IDN', 'RUS', 'VN']
    return f"GarenaMSDK/{random.choice(versions)}({random.choice(models)};Android {random.choice(android_versions)};{random.choice(languages)};{random.choice(countries)};)"

async def ArA_CoLor():
    Tp = ["32CD32", "00BFFF", "00FA9A", "90EE90", "FF4500", "FF6347", "FF69B4", "FF8C00",
          "FF6347", "FFD700", "FFDAB9", "F0F0F0", "F0E68C", "D3D3D3", "A9A9A9", "D2691E",
          "CD853F", "BC8F8F", "6A5ACD", "483D8B", "4682B4", "9370DB", "C71585", "FF8C00", "FFA07A"]
    return random.choice(Tp)

async def xBunnEr():
    bN = [902000126, 902000154, 902000003, 902027018, 902027027, 902039014, 902040027,
          902042011, 902048021, 902048018, 902000027, 902000078, 902000013, 902000093,
          902000100, 902000117, 902000111, 902000151, 902000207, 902000203, 902027016,
          902027018, 902033016]
    return random.choice(bN)

# ═══════════════════════════════════════════════════════════════
# 5. دوال بناء الحزم (Packets) — (تم دمجها وتصحيحها)
# ═══════════════════════════════════════════════════════════════

async def GeneRaTePk(Pk, N, K, V):
    PkEnc = await EnC_PacKeT(Pk, K, V)
    _ = await DecodE_HeX(int(len(PkEnc) // 2))
    if len(_) == 2: HeadEr = N + "000000"
    elif len(_) == 3: HeadEr = N + "00000"
    elif len(_) == 4: HeadEr = N + "0000"
    elif len(_) == 5: HeadEr = N + "000"
    else: raise ValueError("Package length error")
    return bytes.fromhex(HeadEr + _ + PkEnc)

async def xSEndMsg(Msg, Tp, Tp2, id, K, V):
    feilds = {1: id, 2: Tp2, 3: Tp, 4: Msg, 5: 1735129800, 7: 2, 9: {1: "xBesTo - C4", 2: await xBunnEr(), 3: 901048018, 4: 330, 8: "xBesTo - C4", 10: 1, 11: 1, 13: {1: 2}, 14: {1: 12484827014, 2: 8, 3: "\u0010\u0015\b\n\u000b\u0013\f\u000f\u0011\u0004\u0007\u0002\u0003\r\u000e\u0012\u0001\u0005\u0006"}, 12: 0}, 10: "en", 13: {3: 1}}
    Pk = (await CrEaTe_ProTo(feilds)).hex()
    Pk = "080112" + await EnC_Uid(len(Pk) // 2, Tp='Uid') + Pk
    return await GeneRaTePk(Pk, '1201', K, V)

async def xSEndMsgsQ(Msg, id, K, V):
    fields = {1: id, 2: id, 4: Msg, 5: 1756580149, 7: 2, 8: 904990072, 9: {1: "xBe4!sTo - C4", 2: await xBunnEr(), 4: 330, 5: 827001005, 8: "xBe4!sTo - C4", 10: 1, 11: 1, 13: {1: 2}, 14: {1: 1158053040, 2: 8, 3: "\u0010\u0015\b\n\u000b\u0015\f\u000f\u0011\u0004\u0007\u0002\u0003\r\u000e\u0012\u0001\u0005\u0006"}}, 10: "en", 13: {2: 2, 3: 1}}
    Pk = (await CrEaTe_ProTo(fields)).hex()
    Pk = "080112" + await EnC_Uid(len(Pk) // 2, Tp='Uid') + Pk
    return await GeneRaTePk(Pk, '1201', K, V)

async def AuthClan(CLan_Uid, AuTh, K, V):
    fields = {1: 3, 2: {1: int(CLan_Uid), 2: 1, 4: str(AuTh)}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '1201', K, V)

async def AutH_GlobAl(K, V):
    fields = {1: 3, 2: {2: 5, 3: "en"}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '1215', K, V)

async def LagSquad(K, V):
    fields = {1: 15, 2: {1: 1124759936, 2: 1}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '0515', K, V)

async def GeT_Status(PLayer_Uid, K, V):
    PLayer_Uid_hex = await EnC_Uid(PLayer_Uid, Tp='Uid')
    if len(PLayer_Uid_hex) == 8: Pk = f'080112080a04{PLayer_Uid_hex}1005'
    elif len(PLayer_Uid_hex) == 10: Pk = f"080112090a05{PLayer_Uid_hex}1005"
    return await GeneRaTePk(Pk, '0f15', K, V)

async def SPam_Room(Uid, Rm, Nm, K, V):
    fields = {1: 78, 2: {1: int(Rm), 2: f"[{await ArA_CoLor()}]{Nm}", 3: {2: 1, 3: 1}, 4: 330, 5: 1, 6: 201, 10: await xBunnEr(), 11: int(Uid), 12: 1}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '0e15', K, V)

async def GenJoinSquadsPacket(code, K, V):
    fields = {1: 4, 2: {4: bytes.fromhex("01090a0b121920"), 5: str(code), 6: 6, 8: 1, 9: {2: 800, 6: 11, 8: "1.111.1", 9: 5, 10: 1}}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '0515', K, V)

async def GenJoinGlobaL(owner, code, K, V):
    fields = {1: 4, 2: {1: int(owner), 6: 1, 8: 1, 13: "en", 15: str(code), 16: "OR"}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '0515', K, V)

async def FS(K, V, region):
    fields = {1: 9, 2: {1: 13256361202}}
    packet = '0514' if region.lower() == "ind" else "0519" if region.lower() == "bd" else "0515"
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), packet, K, V)

async def Emote_k(TarGeT, idT, K, V, region):
    fields = {1: 21, 2: {1: 804266360, 2: 909000001, 5: {1: TarGeT, 3: idT}}}
    packet = '0514' if region.lower() == "ind" else "0519" if region.lower() == "bd" else "0515"
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), packet, K, V)

async def GeTSQDaTa(D):
    try:
        uid = D['5']['data']['1']['data']
        chat_code = D["5"]["data"]["17"]["data"]
        squad_code = D["5"]["data"]["31"]["data"]
        return uid, chat_code, squad_code
    except KeyError:
        return None, None, None

async def AutH_Chat(T, uid, code, K, V):
    fields = {1: T, 2: {1: uid, 3: "en", 4: str(code)}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '1215', K, V)

async def Msg_Sq(msg, owner, bot, K, V):
    fields = {1: 1, 2: {1: bot, 2: owner, 4: msg, 5: 1757799182, 7: 2, 9: {1: "PLongDev", 2: await xBunnEr(), 3: 909000024, 4: 330, 5: 909000024, 7: 2, 10: 1, 11: 1, 12: 0, 13: {1: 2}, 14: {1: bot, 2: 8, 3: "\u0010\u0015\b\n\u000b\u0013\f\u000f\u0011\u0004\u0007\u0002\u0003\r\u000e\u0012\u0001\u0005\u0006"}}, 10: "ar", 13: {3: 1}, 14: ""}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '1215', K, V)

async def ghost_packet(player_id, secret_code, K, V):
    fields = {1: 61, 2: {1: int(player_id), 2: {1: int(player_id), 2: int(time.time()), 3: "PLongDev", 5: 12, 6: 9999999, 7: 1, 8: {2: 1, 3: 1}, 9: 3}, 3: secret_code}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '0515', K, V)

async def CreateNewSquad(K, V, region):
    fields = {
        1: 1, 2: {2: '011d', 3: 1, 4: 3, 5: 'ar', 8: {1: 'IDC4', 2: 145, 3: 'ME'}, 9: 1, 10: '01030407090a0b12191a201d2729', 11: 1, 13: 1, 14: {1: {6: 56}, 2: 731, 3: '745d59541601024c01015f02020d0905030304570608570d57060d53540402025f5707545301060613050645775945454c18021c051e1a0306491a4760785c53477d735a53486073421b5d5841075642426f5c63610914084e1f005e721f6001467e0c51634263771f5f554642434556660104040f13050445636e74634379505365047256665e405459657766510f615a5250420d11084858416a0d7a470c720065655c5f5a0370584559584a457f43675f460c16024e477a4258430c6050417a45545c47786456597a7a7163545907714109160849667377607d0b4a07657c5c45045f5d784f5b5665096464065875620411050d4d7f7444766661406a6205545d5b5f74507e0b0b535c67580877607d0a1a0148761e795678487f7871465874697177534971666d5a7574677075550d17034503781a675e60787f4d406d7a625d57797d441b47057b026d1a685a0d1102044b0d60040d706067756547767d66777b7f46007346667e43065e5c780813074c5606764057727546596364037054674d590161467f73416209077108', 4: 'w]ZP', 6: 11, 7: '140b7d71715b751011', 8: '1.126.8', 9: 3, 10: 2, 11: '0362625351363559382b505637416456324b796f566c6364724541566d46795954394b384445494d7a4b646d4b4231562f2b5a727577754a307847426c36712b38683863796b56447967524f4e3676493259347a646974684371364b73464d33724e534a4c4274594f3256565a5465786235484c324c39544a7652514c55374a525663696154544d46776e594e4b4c35353150336c5831475150635668615a77396251674b4d30395a4b6a2f4d675a38656d66757a6e4b356f5a6734367841626a7761363273366235636469637867386a6d4e4944594c383638686e756c3044316a4e445636444a4a69614758456154782b5450696c6f69476f58333638497234563266697a63783934436f5562735039765855683438356a626233356a717a5577504365554c55776374534574456d68426c3957453943524873422b76504a39704863323479517a70446c74644779536f6a6a4f573166433343413733374e617255546d734a70355431686b35635853307134557a6f7a6b75684b6d42423067354f4563634b627a68506c585943712f666a59767531624174504d766437486f4e6e39696e53767679796c6156386e315837636b7978384575626b5868414734565069425961556a75667a2b75675a474164356872324c3156615434613143485745702f6b446142364849434b756f705770706c703151373265463252744f62544957487775305a6753474659514266396f6e48744e7a5035336e72457072366f6c5349455354393839414f494858313471384d4a5763546d514267486d6c3456454c617354426d6f2b36764149525752783664617256692f345147566f4c785944593359477a366e513d3d'}, 19: 329, 21: '374f5219', 24: {1: 21}}
    }
    packet = '0514' if region.lower() == "ind" else "0519" if region.lower() == "bd" else "0515"
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), packet, K, V)

async def ChangeSquadTo5(uid, K, V, region):
    fields = {1: 17, 2: {1: int(uid), 2: 1, 3: 4, 4: 1, 5: '011d', 8: 1}}
    packet = '0514' if region.lower() == "ind" else "0519" if region.lower() == "bd" else "0515"
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), packet, K, V)

async def SendInvite(target_uid, K, V, region):
    fields = {1: 2, 2: {1: int(target_uid), 2: 'ME', 4: 1}}
    packet = '0514' if region.lower() == "ind" else "0519" if region.lower() == "bd" else "0515"
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), packet, K, V)

async def OpEnSq(K, V, region):
    return await CreateNewSquad(K, V, region)

async def cHSq(Nu, Uid, K, V, region):
    return await ChangeSquadTo5(Uid, K, V, region)

async def SEnd_InV(Nu, Uid, K, V, region):
    return await SendInvite(Uid, K, V, region)

async def ExiT(idT, K, V):
    fields = {1: 7, 2: {1: idT}}
    return await GeneRaTePk((await CrEaTe_ProTo(fields)).hex(), '0515', K, V)

async def JoinSquadByTeamCode(team_code, K, V, region):
    hh = {1: 4, 2: {4: "\u0001\u0007\t\n\u000b\u0012\u0019 '", 5: str(team_code), 6: 6, 8: 1, 9: {1: "08FFF3BE903F27DF0203110111110000006B0003006800169194106F13CF106E4676251411010404dfe9e8b5ca3ca4f96a3119c00000004f03060301cacfa16d", 2: 130, 3: "tY_S\u0013\b\u0001M\u0002\u0000T\u0000\u0005\u000e\b\t\u0002\u0000\u0003U\u0003\u0001V\u000fR\u000e\tRQ\u0002\u0004\u0005US\u0003XS\u0005\u0001\u0002\u0011\u0001\u0002JuTAEN\u001e\u0002\u001c\u0002\u001f\u0013\b\u0003M\u001cDbz_Q@}p_QOgsC\u001dYVI\u0004UAAj_ga\u0004\u0012\u0000K\u001d\u0007_t\u0019b\bCx\u0002UeGat\u001fTTCBLER`\u0006\u0001\r\f\u0012\u0006\u0005N^^\u0002acH~r\u0004_\u0003RO|\u000bcd_@~`Rnqrgh\n\u0015\nL\\Nh\u0000~G\u000et\u0000eb]VQ\u0006t^F[ZIGxCdZD\u000b\u0011\u0002OA~LP@\u000fcSDyATQApaT^{|wa]\\\u0001E\u000f\u0013\nJfxve}\u0004J\u0003c{YL\u0007^^yDYQf\bhe\u0005_wg\r\u0010\u0007\bEHpX@||\u0002Z\\uTGyA\u0001JP\u0005t~VkTE\u0000J\\\u000b\u0013\nMr\u0018zTzK}qE]vnvwROuheYvwduvQ\r\u001a\u0005M\u0006z\u001dfXfzvHFc~dXUz}O\u001aB\u0005t\u0002i\u001co_\u0004\u0012\u0003\u0007J\u0006b\u0003\u000eqlfvbEstgu~wB\u0001v@`yI\u0002ZPx\f\u0014\u0003NR\u0002yBZvuD_cd\u0004q]lH]\u0007bD}pCe\t\u0004t\n", 4: "w^_R", 6: 11, 7: "\u0014\u0004aqrg\u0015\u0013", 8: "1.126.7", 9: 3, 10: 2, 11: "\u0003bbSQ6wxegh9qAdV2KyoVleA17yPmYF+yTnOrl+JMknmppeUBe5ZsiHueP2mZZ4KOs6b2Ail1S9z3qIeU9hGFZ2M6PP39/zjIc/RFVPAkgDagySswMVmYaPhkzU5IqNPow2843fyQUz9xI10NdMhl1WiI4Y6wCXBotiUS9wSgujQ4j0fWXUyklCxBWo8r27hyoGSVrPdTPXFMnJJpPRRFFmWqc3fWvMg+BNfxSRJOZRSrkzG0nNvSIJ4uZB2pqAlHIPEYx7bI6zsgwUVDiLZJKTUTyuCGbOd1DegDUFfazFesTG1LJknT5WhgzCsrBIy+f2l+LeJe5DW7wEwNaHambM7ECXcJcLIhB9kJJsW0tFvXkk3HSdcQ8N1K6wjSKWhpkW0kV8Zrjj0jkhS/7AZ6T9GJRIA827YDtTorBvbx1UkXjYrqYI1nSa2GaMexGnqlurc5DE3v1R+mUBI9GqmjEPgTSYVBxyeCdQMHaMXGtspAhvkiO84ToU87sP45pylDEfFOVoc/rcmdzWeqlYPsv6txKRtIHcb0cO+MoVShoU8ZUVRDF3znbqzVrscPIfplBaa79lwvQqzRubLl9XY="}, 11: {1: "IDC4", 2: 281, 3: "ME"}, 13: "fr", 16: "7OR\u0019", 20: "\b\u0015", 27: "\bH\u0010\u0003"}}
    return await GeneRaTePk((await CrEaTe_ProTo(hh)).hex(), '0515', K, V)

# ═══════════════════════════════════════════════════════════════
# 6. دوال إضافية (تمت إضافتها من الكود 2 و 3)
# ═══════════════════════════════════════════════════════════════

# دوال من الكود 3
def EnC_AEs_sync(HeX):
    cipher = AES.new(Key, AES.MODE_CBC, Iv)
    return cipher.encrypt(pad(bytes.fromhex(HeX), AES.block_size)).hex()

def DEc_AEs_sync(HeX):
    cipher = AES.new(Key, AES.MODE_CBC, Iv)
    return unpad(cipher.decrypt(bytes.fromhex(HeX)), AES.block_size).hex()

def EnC_PacKeT_sync(HeX, K, V):
    return AES.new(K, AES.MODE_CBC, V).encrypt(pad(bytes.fromhex(HeX), 16)).hex()

def DEc_PacKeT_sync(HeX, K, V):
    return unpad(AES.new(K, AES.MODE_CBC, V).decrypt(bytes.fromhex(HeX)), 16).hex()

def CrEaTe_ProTo_sync(fields):
    packet = bytearray()
    for field, value in fields.items():
        if isinstance(value, dict):
            nested_packet = CrEaTe_ProTo_sync(value)
            packet.extend(CrEaTe_LenGTh_sync(field, nested_packet))
        elif isinstance(value, int):
            packet.extend(CrEaTe_VarianT_sync(field, value))
        elif isinstance(value, (str, bytes)):
            packet.extend(CrEaTe_LenGTh_sync(field, value))
    return packet

def CrEaTe_VarianT_sync(field_number, value):
    field_header = (field_number << 3) | 0
    return EnC_Vr_sync(field_header) + EnC_Vr_sync(value)

def CrEaTe_LenGTh_sync(field_number, value):
    field_header = (field_number << 3) | 2
    encoded_value = value.encode() if isinstance(value, str) else value
    return EnC_Vr_sync(field_header) + EnC_Vr_sync(len(encoded_value)) + encoded_value

def EnC_Vr_sync(N):
    if N < 0: raise ValueError("Negative varint not allowed")
    H = []
    while True:
        BesTo = N & 0x7F
        N >>= 7
        if N: BesTo |= 0x80
        H.append(BesTo)
        if not N: break
    return bytes(H)

def GeneRaTePk_sync(Pk, N, K, V):
    PkEnc = EnC_PacKeT_sync(Pk, K, V)
    _ = DecodE_HeX_sync(int(len(PkEnc) // 2))
    if len(_) == 2: HeadEr = N + "000000"
    elif len(_) == 3: HeadEr = N + "00000"
    elif len(_) == 4: HeadEr = N + "0000"
    elif len(_) == 5: HeadEr = N + "000"
    return bytes.fromhex(HeadEr + _ + PkEnc)

def DecodE_HeX_sync(H):
    R = hex(H)
    F = str(R)[2:]
    return "0" + F if len(F) == 1 else F

def Fix_PackEt_sync(parsed_results):
    result_dict = {}
    for result in parsed_results:
        field_data = {'wire_type': result.wire_type}
        if result.wire_type in ("varint", "string", "bytes"):
            field_data['data'] = result.data
        elif result.wire_type == 'length_delimited':
            field_data["data"] = Fix_PackEt_sync(result.data.results)
        result_dict[result.field] = field_data
    return result_dict

def DeCode_PackEt_sync(input_text):
    try:
        parsed_results = Parser().parse(input_text)
        parsed_results_dict = Fix_PackEt_sync(parsed_results)
        return json.dumps(parsed_results_dict)
    except Exception as e:
        print(f"error {e}")
        return None

def xBunnEr_sync():
    bN = [902000306]
    return random.choice(bN)

def xMsgPr(Msg, Tp, Tp2, id, K, V):
    feilds = {1: id, 2: Tp2, 3: Tp, 4: Msg, 5: 1735129800, 7: 2, 9: {1: "xBesTo - C4­", 2: xBunnEr_sync(), 3: 901048018, 4: 330, 5: 909000014, 8: "xBesTo - C4", 10: 1, 11: random.choice([1]), 13: {1: 2, 2: 1}, 14: {1: 1158053040, 2: 8, 3: "\u0010\u0015\b\n\u000b\u0015\f\u000f\u0011\u0004\u0007\u0002\u0003\r\u000e\u0012\u0001\u0005\u0006"}}, 10: "en", 13: {2: 1, 3: 1}, 14: {}}
    Pk = str(CrEaTe_ProTo_sync(feilds).hex())
    Pk = "080112" + EnC_Uid_sync(len(Pk) // 2, Tp='Uid') + Pk
    return GeneRaTePk_sync(str(Pk), '1215', K, V)

def EnC_Uid_sync(H, Tp):
    e, H = [], int(H)
    while H:
        e.append((H & 0x7F) | (0x80 if H > 0x7F else 0))
        H >>= 7
    return bytes(e).hex() if Tp == 'Uid' else None

def OpenCh(idT, sq, K, V):
    fields = {1: 3, 2: {1: idT, 3: "fr", 4: sq}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '1215', K, V)

def OpenSq(K, V):
    fields = {1: 1, 2: {2: "\u0001", 3: 1, 4: 1, 5: "en", 9: 1, 11: 1, 13: 1, 14: {2: 5756, 6: 11, 8: "1.111.5", 9: 2, 10: 4}}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '0515', K, V)

def ChSq(Nu, Uid, K, V):
    fields = {1: 17, 2: {1: int(Uid), 2: 1, 3: int(Nu - 1), 4: 62, 5: "\u001a", 8: 5, 13: 329}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '0515', K, V)

def ExitSq(id, K, V):
    fields = {1: 7, 2: {1: int(11037044965)}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '0515', K, V)

def MsqSq(msg, idT, K, V):
    fields = {1: 1, 2: {1: 12404281032, 2: idT, 4: msg, 7: 2, 10: "fr", 9: {1: "C4 TEAM", 2: xBunnEr_sync(), 4: 330, 5: 909000014, 8: "C4 TEAM", 10: 1, 11: 1, 12: {1: 2}, 14: {1: 1158053040, 2: 8, 3: "\u0010\u0015\b\n\u000b\u0015\f\u000f\u0011\u0004\u0007\u0002\u0003\r\u000e\u0012\u0001\u0005\u0006"}}, 13: {1: 2, 2: 1}, 14: {}}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '1215', K, V)

def SendSq(Nu, Uid, K, V):
    fields = {1: 2, 2: {1: int(Uid), 2: "ME", 4: int(Nu)}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '0515', K, V)

def JoinSq(code, key, iv):
    fields = {1: 4, 2: {4: bytes.fromhex("01090a0b121920"), 5: str(code), 6: 6, 8: 1, 9: {2: 800, 6: 11, 8: "1.111.1", 9: 5, 10: 1}}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '0515', key, iv)

def GhostSq(player_id, nm, secret_code, key, iv):
    fields = {1: 61, 2: {1: int(player_id), 2: {1: int(player_id), 2: 1159, 3: f"[b][c][{ArA_CoLor_sync()}]{nm}", 5: 12, 6: 999, 7: 1, 8: {2: 1, 3: 1}, 9: 3}, 3: secret_code}}
    return GeneRaTePk_sync(str(CrEaTe_ProTo_sync(fields).hex()), '0515', key, iv)

def ArA_CoLor_sync():
    Tp = ["FF9999", "99FF99", "99CCFF", "FFD700", "FFB6C1", "FFA07A", "98FB98", "E6E6FA", "AFEEEE", "F0E68C", "FFE4B5", "D8BFD8", "FFFACD", "87CEFA", "FFDEAD", "B0E0E6", "FFDAB9", "E0FFFF", "F5DEB3", "FFC0CB", "FFF0F5", "ADD8E6"]
    return random.choice(Tp)

def _V(b, i):
    r = s = 0
    while True:
        c = b[i]; i += 1
        r |= (c & 0x7F) << s
        if c < 0x80: break
        s += 7
    return r, i

def PrOtO(hx):
    b, i, R = bytes.fromhex(hx), 0, {}
    while i < len(b):
        H, i = _V(b, i)
        F, T = H >> 3, H & 7
        if T == 0:
            R[F], i = _V(b, i)
        elif T == 2:
            L, i = _V(b, i)
            S = b[i:i + L]; i += L
            try: R[F] = S.decode()
            except:
                try: R[F] = PrOtO(S.hex())
                except: R[F] = S
        elif T == 5:
            R[F] = int.from_bytes(b[i:i + 4], 'little'); i += 4
        else:
            raise ValueError(f'Unknown wire type: {T}')
    return R

def GeT_KEy(obj, target):
    values = []
    def collect(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == target:
                    values.append(v)
                collect(v)
        elif isinstance(o, list):
            for v in o:
                collect(v)
    collect(obj)
    return values[-1] if values else None

def GuiLd_AccEss(Tg, Nm, Uid, BLk, OwN, AprV):
    return Tg in Nm and Uid not in BLk and Uid in (OwN | AprV)

def ChEck_Commande(id):
    return "<" not in id and ">" not in id and "[" not in id and "]" not in id

def ResTarT_BoT():
    print('\nError In Src! ')
    p = psutil.Process(os.getpid())
    open_files = p.open_files()
    connections = p.net_connections()
    for handler in open_files:
        try:
            os.close(handler.fd)
        except Exception:
            pass
    for conn in connections:
        try:
            conn.close()
        except Exception:
            pass
    sys.path.append(os.path.dirname(os.path.abspath(sys.argv[0])))
    python = sys.executable
    os.execl(python, python, *sys.argv)

def GeT_Time(timestamp):
    last_login = datetime.fromtimestamp(timestamp)
    now = datetime.now()
    diff = now - last_login
    d = diff.days
    h, rem = divmod(diff.seconds, 3600)
    m, s = divmod(rem, 60)
    return d, h, m, s

# ═══════════════════════════════════════════════════════════════
# 7. دوال من الكود 2 (الـ APIs والأدوات)
# ═══════════════════════════════════════════════════════════════

def ToK():
    while True:
        try:
            r = requests.get('https://tokens-asfufvfshnfkhvbb.francecentral-01.azurewebsites.net/ReQuesT?&type=ToKens')
            t = r.text
            i = t.find("ToKens : [")
            if i != -1:
                j = t.find("]", i)
                L = [x.strip(" '\"") for x in t[i+11:j].split(',') if x.strip()]
                if L:
                    with open("token.txt", "w") as f:
                        f.write(random.choice(L))
        except: pass
        time.sleep(5 * 60 * 60)

Thread(target=ToK, daemon=True).start()

def equie_emote(JWT, url):
    url = f"{url}/ChooseEmote"
    headers = {
        "Accept-Encoding": "gzip",
        "Authorization": f"Bearer {JWT}",
        "Connection": "Keep-Alive",
        "Content-Type": "application/x-www-form-urlencoded",
        "Expect": "100-continue",
        "ReleaseVersion": "OB53",
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; G011A Build/PI)",
        "X-GA": "v1 1",
        "X-Unity-Version": "2018.4.11f1",
    }
    data = bytes.fromhex("CA F6 83 22 2A 25 C7 BE FE B5 1F 59 54 4D B3 13")
    requests.post(url, headers=headers, data=data)

def GeTToK():
    if not os.path.exists("token.txt"):
        return ""
    with open("token.txt") as f:
        return f.read().strip()

def Likes(id):
    try:
        text = requests.get(f"https://tokens-asfufvfshnfkhvbb.francecentral-01.azurewebsites.net/ReQuesT?id={id}&type=likes").text
        get = lambda p: re.search(p, text)
        name, lvl, exp, lb, la, lg = (get(r).group(1) if get(r) else None for r in
            [r"PLayer NamE\s*:\s*(.+)", r"PLayer SerVer\s*:\s*(.+)", r"Exp\s*:\s*(\d+)",
             r"LiKes BeFore\s*:\s*(\d+)", r"LiKes After\s*:\s*(\d+)", r"LiKes GiVen\s*:\s*(\d+)"])
        return name, f"{lvl}" if lvl else None, int(lb) if lb else None, int(la) if la else None, int(lg) if lg else None
    except: return None, None, None, None, None

def Requests_SPam(id):
    Api = requests.get(f'https://tokens-asfufvfshnfkhvbb.francecentral-01.azurewebsites.net/ReQuesT?id={id}&type=spam')
    if Api.status_code in [200, 201] and '[SuccessFuLy] -> SenDinG Spam ReQuesTs !' in Api.text: return True
    else: return False

def GeT_Name(uid, Token):
    data = bytes.fromhex(EnC_AEs_sync(f"08{EnC_Uid_sync(uid, Tp='Uid')}1007"))
    url = "https://clientbp.common.ggbluefox.com/GetPlayerPersonalShow"
    headers = {
        'X-Unity-Version': '2018.4.11f1',
        'ReleaseVersion': 'OB53',
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-GA': 'v1 1',
        'Authorization': f'Bearer {GeTToK()}',
        'Content-Length': '16',
        'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 7.1.2; ASUS_Z01QD Build/QKQ1.190825.002)',
        'Host': 'clientbp.ggblueshark.com',
        'Connection': 'Keep-Alive',
        'Accept-Encoding': 'gzip'
    }
    response = requests.post(url, headers=headers, data=data, verify=False)
    if response.status_code in (200, 201):
        packet = binascii.hexlify(response.content).decode('utf-8')
        BesTo_data = json.loads(DeCode_PackEt_sync(packet))
        try:
            return BesTo_data["1"]["data"]["3"]["data"]
        except: return ''
    else: return ''

def GeT_PLayer_InFo(uid, Token):
    data = bytes.fromhex(EnC_AEs_sync(f"08{EnC_Uid_sync(uid, Tp='Uid')}1007"))
    url = "https://clientbp.common.ggbluefox.com/GetPlayerPersonalShow"
    headers = {
        'X-Unity-Version': '2018.4.11f1',
        'ReleaseVersion': 'OB53',
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-GA': 'v1 1',
        'Authorization': f'Bearer {GeTToK()}',
        'Content-Length': '16',
        'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 7.1.2; ASUS_Z01QD Build/QKQ1.190825.002)',
        'Host': 'clientbp.ggblueshark.com',
        'Connection': 'Keep-Alive',
        'Accept-Encoding': 'gzip'
    }
    response = requests.post(url, headers=headers, data=data, verify=False)
    if response.status_code in (200, 201):
        packet = binascii.hexlify(response.content).decode('utf-8')
        BesTo_data = json.loads(DeCode_PackEt_sync(packet))
        NoCLan = False
        try:
            a1 = str(BesTo_data["1"]["data"]["1"]["data"])
            a2 = BesTo_data["1"]["data"]["21"]["data"]
            a3 = BesTo_data["1"]["data"]["3"]["data"]
            player_server = BesTo_data["1"]["data"]["5"]["data"]
            player_bio = BesTo_data["9"]["data"]["9"]["data"]
            player_level = BesTo_data["1"]["data"]["6"]["data"]
            account_date = datetime.fromtimestamp(BesTo_data["1"]["data"]["44"]["data"]).strftime("%I:%M %p - %d/%m/%y")
            last_login = datetime.fromtimestamp(BesTo_data["1"]["data"]["24"]["data"]).strftime("%I:%M %p - %d/%m/%y")
            try:
                clan_id = BesTo_data["6"]["data"]["1"]["data"]
                clan_name = BesTo_data["6"]["data"]["2"]["data"]
                clan_leader = BesTo_data["6"]["data"]["3"]["data"]
                clan_level = BesTo_data["6"]["data"]["4"]["data"]
                clan_members_num = BesTo_data["6"]["data"]["6"]["data"]
                clan_leader_name = BesTo_data["7"]["data"]["3"]["data"]
            except:
                NoCLan = True
            if NoCLan:
                a = f'''
[b][c][90EE90] [SuccessFully] - Get PLayer s'InFo !

[FFFF00][1] - ProFile InFo :
[ffffff]
 Name : {a3}
 Uid : {xMsGFixinG(a1)}
 Likes : {xMsGFixinG(a2)}
 LeveL : {player_level}
 Server : {player_server}
 Bio : {player_bio}
 Creating : {account_date}
 LasT LoGin : {last_login}

  [90EE90]Dev : C4 Team OfficieL\n'''
                a = a.replace('[i]', '')
                return a
            else:
                a = f'''
[b][c][90EE90] [SuccessFully] - Get PLayer s'InFo !

[FFFF00][1] - ProFile InFo :
[ffffff]
 Name : {a3}
 Uid : {xMsGFixinG(a1)}
 Likes : {xMsGFixinG(a2)}
 LeveL : {player_level}
 Server : {player_server}
 Bio : {player_bio}
 Creating : {account_date}
 LasT LoGin : {last_login}

[b][c][FFFF00][2] - Guild InFo :
[ffffff]
 Guild Name : {clan_name}
 Guild Uid : {xMsGFixinG(clan_id)}
 Guild LeveL : {clan_level}
 Guild Members : {clan_members_num}
 Leader s'Uid : {xMsGFixinG(clan_leader)}
 Leader s'Name : {clan_leader_name}

  [90EE90]Dev : C4 Team OfficieL\n'''
                a = a.replace('[i]', '')
                return a
        except Exception as e:
            return f'\n[b][c][FFD700]FaiLEd GeTinG PLayer InFo !\n'
    else:
        return f'\n[b][c][FFD700]FaiLEd GeTinG PLayer InFo !\n'

def DeLet_Uid(id, Tok):
    print(f' Done FuckinG > {id} ')
    url = 'https://clientbp.common.ggbluefox.com/RemoveFriend'
    headers = {
        'X-Unity-Version': '2018.4.11f1',
        'ReleaseVersion': 'OB53',
        'Content-Type': 'application/x-www-form-urlencoded',
        'X-GA': 'v1 1',
        'Authorization': f'Bearer {Tok}',
        'Content-Length': '16',
        'User-Agent': 'Dalvik/2.1.0 (Linux; U; Android 7.1.2; ASUS_Z01QD Build/QKQ1.190825.002)',
        'Host': 'clientbp.ggblueshark.com',
        'Connection': 'Keep-Alive',
        'Accept-Encoding': 'gzip'
    }
    data = bytes.fromhex(EnC_AEs_sync(f"08a7c4839f1e10{EnC_Uid_sync(id, Tp='Uid')}"))
    ResPonse = requests.post(url, headers=headers, data=data, verify=False)
    if ResPonse.status_code == 400 and 'BR_FRIEND_NOT_SAME_REGION' in ResPonse.text:
        return f'[b][c]Id : {xMsGFixinG(id)} Not In Same Region !'
    elif ResPonse.status_code == 200:
        return f'[b][c]Good Response Done Delete Id : {xMsGFixinG(id)} !'
    else:
        return f'[b][c]Erorr !'

def ChEck_The_Uid(id):
    Api = requests.get("https://panel-g2ccathtf6gdcmdw.polandcentral-01.azurewebsites.net/Uids")
    if Api.status_code not in [200, 201]:
        return False
    lines = Api.text.splitlines()
    for i, line in enumerate(lines):
        if f' - Uid : {id}' in line:
            expire, status = None, None
            for sub_line in lines[i:]:
                if "Expire In" in sub_line:
                    expire = re.search(r"Expire In\s*:\s*(.*)", sub_line).group(1).strip()
                if "Status" in sub_line:
                    status = re.search(r"Status\s*:\s*(\w+)", sub_line).group(1)
                if expire and status: return status, expire
            return False
    return False

# ═══════════════════════════════════════════════════════════════
# 8. دوال من الكود 3 (المزامنة)
# ═══════════════════════════════════════════════════════════════
def generate_random_color():
    color_list = [
        "[00FF00][b][c]", "[FFDD00][b][c]", "[3813F3][b][c]", "[FF0000][b][c]",
        "[0000FF][b][c]", "[FFA500][b][c]", "[DF07F8][b][c]", "[11EAFD][b][c]",
        "[DCE775][b][c]", "[A8E6CF][b][c]", "[7CB342][b][c]", "[FF0000][b][c]",
        "[FFB300][b][c]", "[90EE90][b][c]", "[FF4500][b][c]", "[FFD700][b][c]",
        "[32CD32][b][c]", "[87CEEB][b][c]", "[9370DB][b][c]", "[FF69B4][b][c]",
        "[8A2BE2][b][c]", "[00BFFF][b][c]", "[1E90FF][b][c]", "[20B2AA][b][c]",
        "[00FA9A][b][c]", "[008000][b][c]", "[FFFF00][b][c]", "[FF8C00][b][c]",
        "[DC143C][b][c]", "[FF6347][b][c]", "[FFA07A][b][c]", "[FFDAB9][b][c]",
        "[CD853F][b][c]", "[D2691E][b][c]", "[BC8F8F][b][c]", "[F0E68C][b][c]",
        "[556B2F][b][c]", "[808000][b][c]", "[4682B4][b][c]", "[6A5ACD][b][c]",
        "[7B68EE][b][c]", "[8B4513][b][c]", "[C71585][b][c]", "[4B0082][b][c]",
        "[B22222][b][c]", "[228B22][b][c]", "[8B008B][b][c]", "[483D8B][b][c]",
        "[556B2F][b][c]", "[800000][b][c]", "[008080][b][c]", "[000080][b][c]",
        "[800080][b][c]", "[808080][b][c]", "[A9A9A9][b][c]", "[D3D3D3][b][c]", "[F0F0F0][b][c]"
    ]
    return random.choice(color_list)

def Device():
    versions = ['4.0.18P6', '4.0.19P7', '4.0.20P1', '4.1.0P3', '4.1.5P2', '4.2.1P8',
                '4.2.3P1', '5.0.1B2', '5.0.2P4', '5.1.0P1', '5.2.0B1', '5.2.5P3',
                '5.3.0B1', '5.3.2P2', '5.4.0P1', '5.4.3B2', '5.5.0P1', '5.5.2P3']
    models = ['SM-A125F', 'SM-A225F', 'SM-A325M', 'SM-A515F', 'SM-A725F', 'SM-M215F', 'SM-M325FV',
              'Redmi 9A', 'Redmi 9C', 'POCO M3', 'POCO M4 Pro', 'RMX2185', 'RMX3085',
              'moto g(9) play', 'CPH2239', 'V2027', 'OnePlus Nord', 'ASUS_Z01QD']
    android_versions = ['9', '10', '11', '12', '13', '14']
    languages = ['en-US', 'es-MX', 'pt-BR', 'id-ID', 'ru-RU', 'hi-IN']
    countries = ['USA', 'MEX', 'BRA', 'IDN', 'RUS', 'IND']
    return random.choice(models)

def xMsgPr_sync(Msg, Tp, Tp2, id, K, V):
    feilds = {
        1: id,
        2: Tp2,
        3: Tp,
        4: Msg,
        5: 1735129800,
        7: 2,
        9: {
            1: "xBesTo - C4­",
            2: xBunnEr_sync(),
            3: 901048018,
            4: 330,
            5: 909000014,
            8: "xBesTo - C4",
            10: 1,
            11: random.choice([1]),
            13: {1: 2, 2: 1},
            14: {1: 1158053040, 2: 8, 3: "\u0010\u0015\b\n\u000b\u0015\f\u000f\u0011\u0004\u0007\u0002\u0003\r\u000e\u0012\u0001\u0005\u0006"}
        },
        10: "en",
        13: {2: 1, 3: 1},
        14: {}
    }
    Pk = str(CrEaTe_ProTo_sync(feilds).hex())
    Pk = "080112" + EnC_Uid_sync(len(Pk) // 2, Tp='Uid') + Pk
    return GeneRaTePk_sync(str(Pk), '1215', K, V)


# ═══════════════════════════════════════════════════════════════
# 9. دوال `GeT_PLayer_InFo` و `DeLet_Uid` من الكود 2 (مصححة)
# ═══════════════════════════════════════════════════════════════
# (هذه الدوال موجودة بالفعل أعلاه في القسم 7)


# ═══════════════════════════════════════════════════════════════
# 10. تصدير جميع الدوال
# ═══════════════════════════════════════════════════════════════
__all__ = [
    # AES
    'EnC_AEs', 'DEc_AEs', 'EnC_PacKeT', 'DEc_PacKeT',
    'EnC_AEs_sync', 'DEc_AEs_sync', 'EnC_PacKeT_sync', 'DEc_PacKeT_sync',
    # Protobuf
    'EnC_Uid', 'EnC_Vr', 'DEc_Uid', 'CrEaTe_VarianT', 'CrEaTe_LenGTh', 'CrEaTe_ProTo',
    'DecodE_HeX', 'Fix_PackEt', 'DeCode_PackEt',
    'EnC_Uid_sync', 'EnC_Vr_sync', 'CrEaTe_VarianT_sync', 'CrEaTe_LenGTh_sync', 'CrEaTe_ProTo_sync',
    'DecodE_HeX_sync', 'Fix_PackEt_sync', 'DeCode_PackEt_sync',
    # Utility
    'xMsGFixinG', 'Ua', 'ArA_CoLor', 'xBunnEr',
    'ArA_CoLor_sync', 'xBunnEr_sync', 'generate_random_color', 'Device',
    # Packets
    'GeneRaTePk', 'xSEndMsg', 'xSEndMsgsQ', 'AuthClan', 'AutH_GlobAl', 'LagSquad',
    'GeT_Status', 'SPam_Room', 'GenJoinSquadsPacket', 'GenJoinGlobaL', 'FS',
    'Emote_k', 'GeTSQDaTa', 'AutH_Chat', 'Msg_Sq', 'ghost_packet',
    'CreateNewSquad', 'ChangeSquadTo5', 'SendInvite', 'OpEnSq', 'cHSq', 'SEnd_InV',
    'ExiT', 'JoinSquadByTeamCode',
    'GeneRaTePk_sync', 'xMsgPr', 'OpenCh', 'OpenSq', 'ChSq', 'ExitSq',
    'MsqSq', 'SendSq', 'JoinSq', 'GhostSq',
    # APIs
    'ToK', 'equie_emote', 'GeTToK', 'Likes', 'Requests_SPam', 'GeT_Name',
    'GeT_PLayer_InFo', 'DeLet_Uid', 'ChEck_The_Uid',
    # Misc
    'PrOtO', 'GeT_KEy', 'GuiLd_AccEss', 'ChEck_Commande', 'ResTarT_BoT', 'GeT_Time',
]

print("✅ xC4_Unified.py loaded — all functions ready")