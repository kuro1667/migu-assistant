#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ミグアシスタント —— プチプラネット（星布谷地）生物レーダー（外部読み取り専用・非注入）
シーン内の Cre_* オブジェクトの出現／消失を監視し、日本語名＋レア度を小ウィンドウで表示します。

使い方（管理者権限）：radar.bat
"""
import ctypes, ctypes.wintypes as wt, struct, sys, time, collections, re, json, os
import threading

import numpy as np

_log = None

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi', use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_VM_READ = 0x0010
MEM_COMMIT = 0x1000
MEM_IMAGE = 0x1000000
PAGE_GUARD = 0x100
PAGE_NOACCESS = 0x01
LIST_MODULES_ALL = 0x03
READABLE = {0x02, 0x04, 0x20, 0x40, 0x08, 0x80}
CHUNK = 32 << 20
NAME_OFF = 0x50
ACTIVE_OFF = 0x46
LIMIT = 0x7FFFFFFFFFFF
if getattr(sys, 'frozen', False):
    HERE = os.path.dirname(sys.executable)          # exe と同階層：ユーザー編集可能
    RES = getattr(sys, '_MEIPASS', HERE)            # バンドル済みリソース
else:
    HERE = RES = os.path.dirname(os.path.abspath(__file__))

# windowed モードでは stdout/stderr が None になるためログファイルへリダイレクト
if sys.stdout is None or sys.stderr is None:
    try:
        _log = open(os.path.join(HERE, 'radar.log'), 'w', encoding='utf-8', buffering=1)
    except Exception:
        _log = open(os.devnull, 'w', encoding='utf-8')
    if sys.stdout is None:
        sys.stdout = _log
    if sys.stderr is None:
        sys.stderr = _log


def data_path(name):
    """exe 同階層のファイルを優先し（ユーザー編集可）、無ければ同梱リソースを使用"""
    p = os.path.join(HERE, name)
    if os.path.exists(p):
        return p
    p2 = os.path.join(RES, name)
    return p2 if os.path.exists(p2) else p

# ---------- 中国語名フォールバック辞書（元データ保持・検索互換用） ----------
CN = {
    'aolongxia': '澳洲龙虾', 'aoxia': '螯虾', 'beilei': '贝类', 'fangxie': '方蟹',
    'haidan': '海胆', 'haihudie': '海蝴蝶', 'haixing': '海星', 'jijuxie': '寄居蟹',
    'longxia': '龙虾', 'luo': '螺', 'pangxie': '螃蟹', 'pipixia': '皮皮虾',
    'ruantidongwu': '软体动物', 'shenshuishi': '深海石', 'xia': '虾',
    'smallshadow': '小鱼影', 'mediumshadow': '中型鱼影', 'bigshadow': '大型鱼影',
    'hugeshadow': '巨型鱼影', 'specialshadow': '特殊鱼影', 'mediumshadowfin': '中型鱼影·鳍',
    'cebianxing': '侧扁型鱼', 'changshexing': '长蛇型鱼', 'fangchuixing': '纺锤型鱼',
    'jinqiangyu': '金枪鱼', 'longyuxing': '龙鱼型', 'pingbianxing': '平扁型鱼',
    'pingyuxing': '平鱼型', 'xiangqiuxing': '箱球型鱼', 'yueliangyu': '月亮鱼',
    'bihu': '壁虎', 'bufeijiachong': '不飞甲虫', 'dafeie': '大飞蛾', 'dahudie': '大蝴蝶',
    'feixingjiachong': '飞行甲虫', 'huangchong': '蝗虫', 'hudie': '蝴蝶', 'mifeng': '蜜蜂',
    'qiaopitanglang': '俏皮螳螂', 'qingting': '蜻蜓', 'shufu': '鼠妇', 'tanglang': '螳螂',
    'woniu': '蜗牛', 'xiaofeie': '小飞蛾', 'xiaohudie': '小蝴蝶',
    'xuechong': '血虫', 'hubandie': '虎斑蝶', 'huwenjianweifengdie': '虎纹间尾凤蝶',
    'miguanyi': '米罐蚁', 'heilichiqing': '黑丽翅蜻', 'bujiachong': '步甲虫',
    'heifeng': '黑蜂', 'huangqing': '黄蜻', 'muxingshufu': '木星鼠妇',
    'xiaochoushufu': '小丑鼠妇', 'xuerenshufu': '雪人鼠妇',
    'lujiaohuashanhu': '鹿角花珊瑚', 'shenshuilujiaoshanhu': '深水鹿角珊瑚',
    'lvyuanbianjiaoyejia': '绿缘边郊野甲', 'muxingshufu': '木星鼠妇', 'xiongfeng': '熊蜂',
    'zhengzhiaijiexie': '正直爱洁蟹', 'jinxiulongxia': '锦绣龙虾', 'zhubei': '珠贝',
    'huwenduixia': '虎纹对虾', 'jijuxie': '寄居蟹', 'bowenlongxia': '波纹龙虾',
    'shenshuilujiaoshanhu': '深水鹿角珊瑚', 'lujiaohuashanhu': '鹿角花珊瑚',
    'haiouge': '海鸥蛤', 'maozhuage': '猫爪蛤', 'ziluo': '紫螺', 'caoyu': '草鱼',
    'shiwenyu': '石纹鱼', 'luofeiyu': '罗非鱼', 'makouyu': '马口鱼', 'caishipangpi': '彩色胖皮',
    'feicuibanmayu': '翡翠斑马鱼', 'lantangwangyu': '蓝唐王鱼', 'landaihebaoyu': '蓝带荷包鱼',
    'qingzhuyu': '青竹鱼',
}

# ---------- レア度：公式 5 段階に基づく初期分類 ----------
# 公式段階：White 白 / Green 緑 / Purple 紫 / Gold 金 / Prismatic 虹
# 同ディレクトリの rarities.json / user_rarity.json で上書き可能
RARITY = {}
for k in ['smallshadow', 'mediumshadow', 'mifeng', 'hudie', 'qingting', 'huangchong',
          'woniu', 'beilei', 'luo', 'xia']:
    RARITY[k] = '白'
for k in ['bigshadow', 'pangxie', 'jijuxie', 'haixing', 'pipixia', 'shufu', 'bihu',
          'xiaohudie', 'xiaofeie', 'feixingjiachong', 'bufeijiachong']:
    RARITY[k] = '緑'
for k in ['jinqiangyu', 'cebianxing', 'fangchuixing', 'changshexing', 'tanglang',
          'dahudie', 'haidan', 'dafeie', 'longxia']:
    RARITY[k] = '紫'
for k in ['hugeshadow', 'yueliangyu', 'longyuxing', 'xiangqiuxing', 'aolongxia',
          'zhengzhiaijiexie', 'jinxiulongxia', 'shenshuilujiaoshanhu']:
    RARITY[k] = '金'
for k in ['specialshadow', 'mediumshadowfin']:
    RARITY[k] = '虹'

# 外部上書き（優先度：user_rarity.json > rarities.json > 内蔵）
try:
    p = data_path('rarities.json')
    if os.path.exists(p):
        RARITY.update({k: v for k, v in json.load(open(p, encoding='utf-8')).items()
                       if not k.startswith('_')})
except Exception:
    pass
USER_R = {}
try:
    p = data_path('user_rarity.json')
    if os.path.exists(p):
        USER_R = {k: v for k, v in json.load(open(p, encoding='utf-8')).items()
                  if not k.startswith('_')}
        RARITY.update(USER_R)
except Exception:
    USER_R = {}

RCOLOR = {'白': '#f1f5f9', '绿': '#4ade80', '緑': '#4ade80', '紫': '#c084fc',
          '金': '#fbbf24', '炫彩': '#f472b6', '虹': '#f472b6', '?': '#4d5563'}

# ライトテーマ時のレア度配色（白は視認性確保のため暗めに調整）
RCOLOR_LIGHT = {'白': '#475569', '绿': '#15803d', '緑': '#15803d', '紫': '#7c3aed',
                '金': '#b45309', '炫彩': '#be185d', '虹': '#be185d', '?': '#94a3b8'}


def rcol(rank, theme='dark'):
    """テーマに応じたレア度カラーを返す"""
    if theme == 'light':
        return RCOLOR_LIGHT.get(rank, '#94a3b8')
    return RCOLOR.get(rank, '#4d5563')


class MODULEINFO(ctypes.Structure):
    _fields_ = [("lpBaseOfDll", ctypes.c_void_p),
                ("SizeOfImage", wt.DWORD),
                ("EntryPoint", ctypes.c_void_p)]


class MBI64(ctypes.Structure):
    _fields_ = [("BaseAddress", ctypes.c_ulonglong),
                ("AllocationBase", ctypes.c_ulonglong),
                ("AllocationProtect", wt.DWORD),
                ("__a1", wt.DWORD),
                ("RegionSize", ctypes.c_ulonglong),
                ("State", wt.DWORD),
                ("Protect", wt.DWORD),
                ("Type", wt.DWORD),
                ("__a2", wt.DWORD)]


k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]; k32.OpenProcess.restype = wt.HANDLE
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p,
                                  ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
k32.ReadProcessMemory.restype = wt.BOOL
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI64), ctypes.c_size_t]
k32.VirtualQueryEx.restype = ctypes.c_size_t
psapi.EnumProcessModulesEx.argtypes = [wt.HANDLE, ctypes.POINTER(wt.HMODULE), wt.DWORD,
                                       ctypes.POINTER(wt.DWORD), wt.DWORD]
psapi.GetModuleInformation.argtypes = [wt.HANDLE, wt.HMODULE, ctypes.POINTER(MODULEINFO), wt.DWORD]
psapi.GetModuleBaseNameW.argtypes = [wt.HANDLE, wt.HMODULE, wt.LPWSTR, wt.DWORD]


def read_mem(h, addr, size):
    if not addr or size <= 0:
        return None
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    if not k32.ReadProcessMemory(ctypes.c_void_p(h), ctypes.c_void_p(addr), buf,
                                 ctypes.c_size_t(size), ctypes.byref(got)):
        return None
    return buf.raw[:got.value]


def enum_modules(h):
    arr = (wt.HMODULE * 1024)(); needed = wt.DWORD(0)
    if not psapi.EnumProcessModulesEx(ctypes.c_void_p(h), arr, ctypes.sizeof(arr),
                                      ctypes.byref(needed), LIST_MODULES_ALL):
        return []
    out = []
    for i in range(needed.value // ctypes.sizeof(wt.HMODULE)):
        mi = MODULEINFO()
        if psapi.GetModuleInformation(ctypes.c_void_p(h), arr[i], ctypes.byref(mi), ctypes.sizeof(mi)):
            nm = ctypes.create_unicode_buffer(260)
            psapi.GetModuleBaseNameW(ctypes.c_void_p(h), arr[i], nm, 260)
            out.append((nm.value, mi.lpBaseOfDll or 0, mi.SizeOfImage))
    return out


def pe_sections(h, base):
    hdr = read_mem(h, base, 0x1000)
    if not hdr or hdr[:2] != b'MZ':
        return []
    e = struct.unpack_from('<I', hdr, 0x3C)[0]
    if hdr[e:e + 4] != b'PE\0\0':
        return []
    n = struct.unpack_from('<H', hdr, e + 6)[0]
    opt = struct.unpack_from('<H', hdr, e + 20)[0]
    off = e + 24 + opt
    out = []
    for i in range(n):
        o = off + i * 40
        nm = hdr[o:o + 8].rstrip(b'\0').decode('ascii', 'replace')
        vs = struct.unpack_from('<I', hdr, o + 8)[0]
        va = struct.unpack_from('<I', hdr, o + 12)[0]
        out.append((nm, base + va, vs))
    return out


# ---------- バッチメモリ読み取り（パフォーマンスの要）----------
_NAME_CACHE = {}          # GameObject アドレス -> (名前ポインタ, 名前文字列)


def _read_block(h, addr, size):
    """メモリブロックを読み取る（失敗時は None）"""
    if size <= 0 or size > (8 << 20):
        return None
    buf = ctypes.create_string_buffer(size)
    got = ctypes.c_size_t(0)
    ok = k32.ReadProcessMemory(ctypes.c_void_p(h), ctypes.c_void_p(addr), buf,
                               ctypes.c_size_t(size), ctypes.byref(got))
    if not ok:
        return None
    return buf.raw[:got.value]


def batch_name_ptrs(h, addrs, chunk=256 << 10):
    """全 GameObject の +0x50 名前ポインタを一括読み取りして {addr: ptr} を返す"""
    out = {}
    arr = sorted(addrs)
    n = len(arr)
    i = 0
    while i < n:
        lo = arr[i]
        j = i + 1
        while j < n and arr[j] - lo < chunk:
            j += 1
        hi = arr[j - 1]
        span = hi - lo + NAME_OFF + 8
        blob = _read_block(h, lo, span)
        if blob is not None:
            m = len(blob)
            for k in range(i, j):
                off = arr[k] - lo
                if off + NAME_OFF + 8 <= m:
                    out[arr[k]] = struct.unpack_from('<Q', blob, off + NAME_OFF)[0]
        else:
            for k in range(i, j):
                b = read_mem(h, arr[k], NAME_OFF + 8)
                if b and len(b) >= NAME_OFF + 8:
                    out[arr[k]] = struct.unpack_from('<Q', b, NAME_OFF)[0]
        i = j
    return out


def batch_names(h, addrs):
    """{addr: name} を返す。ポインタが変わっていなければキャッシュを再利用"""
    ptrs = batch_name_ptrs(h, addrs)
    want = {}
    for a, pt in ptrs.items():
        if pt < 0x10000 or (pt & 7):
            continue
        c = _NAME_CACHE.get(a)
        if c and c[0] == pt:
            continue
        want.setdefault(pt, []).append(a)

    if want:
        sarr = sorted(want)
        n = len(sarr)
        i = 0
        chunk = 512 << 10
        while i < n:
            lo = sarr[i]
            j = i + 1
            while j < n and sarr[j] - lo < chunk:
                j += 1
            hi = sarr[j - 1]
            blob = _read_block(h, lo, hi - lo + 96)
            if blob is not None:
                m = len(blob)
                for k in range(i, j):
                    off = sarr[k] - lo
                    if off >= m:
                        continue
                    end = blob.find(b'\x00', off, min(off + 96, m))
                    if end <= off:
                        continue
                    try:
                        txt = blob[off:end].decode('utf-8')
                    except UnicodeDecodeError:
                        continue
                    if not txt:
                        continue
                    for a in want[sarr[k]]:
                        _NAME_CACHE[a] = (sarr[k], txt)
            else:
                for k in range(i, j):
                    txt = cstr(h, sarr[k], 96)
                    if txt:
                        for a in want[sarr[k]]:
                            _NAME_CACHE[a] = (sarr[k], txt)
            i = j

    out = {}
    for a, pt in ptrs.items():
        c = _NAME_CACHE.get(a)
        if c and c[0] == pt:
            out[a] = c[1]
    return out


def find_pid(hint='PetitPlanet'):
    import subprocess
    out = subprocess.run(['tasklist', '/FO', 'CSV', '/NH'], capture_output=True,
                         text=True, encoding='mbcs', errors='replace').stdout
    for line in out.splitlines():
        p = [x.strip('"') for x in line.split('","')]
        if p and p[0].lower().startswith(hint.lower()):
            return int(p[1])
    return None


def iter_regions(h):
    addr = 0x10000
    while addr < 0x7FFFFFFFFFFF:
        mbi = MBI64()
        if not k32.VirtualQueryEx(ctypes.c_void_p(h), ctypes.c_void_p(addr),
                                  ctypes.byref(mbi), ctypes.sizeof(mbi)):
            break
        yield mbi
        nxt = mbi.BaseAddress + mbi.RegionSize
        if nxt <= addr:
            break
        addr = nxt


def build_vtable_set(h, up_base):
    secs = pe_sections(h, up_base)
    text = next((s for s in secs if s[0] == '.text'), None)
    rdata = [s for s in secs if 'rdata' in s[0].lower()]
    if not text or not rdata:
        return None
    t_lo, t_hi = text[1], text[1] + text[2]
    vt = []
    for name, va, size in rdata:
        blob = read_mem(h, va, size)
        if not blob:
            continue
        m = len(blob) // 8 * 8
        a = np.frombuffer(blob[:m], dtype=np.uint64)
        for i in np.flatnonzero((a >= t_lo) & (a < t_hi)):
            vt.append(va + int(i) * 8)
    return np.array(sorted(set(vt)), dtype=np.uint64)


def scan_objects(h, vt_set):
    vt_sorted = np.sort(vt_set)
    lo, hi = int(vt_sorted[0]), int(vt_sorted[-1]) + 8
    found = collections.defaultdict(list)
    for mbi in iter_regions(h):
        if mbi.State != MEM_COMMIT or (mbi.Protect & (PAGE_GUARD | PAGE_NOACCESS)):
            continue
        if (mbi.Protect & 0xFF) not in READABLE or mbi.Type == MEM_IMAGE:
            continue
        base, size = mbi.BaseAddress, mbi.RegionSize
        off = 0
        while off < size:
            n = min(CHUNK, size - off)
            blob = read_mem(h, base + off, n)
            if not blob:
                off += n
                continue
            m = len(blob) // 8 * 8
            if m >= 8:
                a = np.frombuffer(blob[:m], dtype=np.uint64)
                idx = np.flatnonzero((a >= lo) & (a < hi))
                if idx.size:
                    ok = np.isin(a[idx], vt_set)
                    for j in np.flatnonzero(ok):
                        pos = int(idx[j])
                        found[int(a[pos])].append(base + off + pos * 8)
            off += n
    return found


def cstr(h, addr, maxlen=96):
    b = read_mem(h, addr, maxlen)
    if not b:
        return None
    e = b.find(b'\x00')
    if e < 1:
        return None
    try:
        return b[:e].decode('utf-8') or None
    except UnicodeDecodeError:
        return None


def get_name(h, go_addr):
    b = read_mem(h, go_addr, NAME_OFF + 8)
    if not b or len(b) < NAME_OFF + 8:
        return None
    return cstr(h, struct.unpack_from('<Q', b, NAME_OFF)[0])


def parse_cre(name):
    """Cre_2biobeach_mifeng_lod0(Clone) / 4insect_heifeng -> (group, key, raw)"""
    n = re.sub(r'\(Clone\)$', '', name)
    n = re.sub(r'_(lod0|lodroot|body|normalwing|effwing|wing|Simplified)\b.*$', '', n, flags=re.I)
    m = re.match(r'^(?:\d+_)?Cre_(\d_?[a-z]+)_(.+)$', n, re.I)
    if m:
        return (m.group(1).lower().replace('_', ''), m.group(2).lower(), n)
    m = re.match(r'^(\d_?[a-z]+)_(.+)$', n, re.I)          # 4insect_heifeng / 4_insect_xxx
    if m:
        return (m.group(1).lower().replace('_', ''), m.group(2).lower(), n)
    m = re.match(r'^(?:\d+_)?Cre_(.+)$', n, re.I)
    if m:
        return ('', m.group(1).lower(), n)
    return None


# 元データの中国語マッピング（図鑑由来）
ID2CN = {}
try:
    _p = data_path('id2cn.json')
    if os.path.exists(_p):
        ID2CN = json.load(open(_p, encoding='utf-8'))
except Exception:
    ID2CN = {}

CODEX = []
try:
    _p = data_path('codex.json')
    if os.path.exists(_p):
        CODEX = json.load(open(_p, encoding='utf-8'))
except Exception:
    CODEX = []

ICON_DIR = os.path.join(HERE, 'icons')
if not os.path.isdir(ICON_DIR):
    ICON_DIR = os.path.join(RES, 'icons')
ICONS = {}
try:
    _p = os.path.join(ICON_DIR, 'index.json')
    if os.path.exists(_p):
        ICONS = json.load(open(_p, encoding='utf-8'))
except Exception:
    ICONS = {}

ID2AREA = {}
try:
    _p = data_path('id2area.json')
    if os.path.exists(_p):
        ID2AREA = json.load(open(_p, encoding='utf-8'))
except Exception:
    ID2AREA = {}

# 日本語ローカライズ辞書（元の中国語データを保持したまま上書き表示）
ID2JA = {}
try:
    _p = data_path('id2ja.json')
    if os.path.exists(_p):
        ID2JA = {k: v for k, v in json.load(open(_p, encoding='utf-8')).items()
                 if not k.startswith('_')}
except Exception:
    ID2JA = {}

JA_TERMS = {}
try:
    _p = data_path('ja_terms.json')
    if os.path.exists(_p):
        JA_TERMS = json.load(open(_p, encoding='utf-8'))
except Exception:
    JA_TERMS = {}

JA_CAT = JA_TERMS.get('category', {})
JA_CODEX_CN = JA_TERMS.get('codex_cn2ja', {})
UI_FONT = 'Yu Gothic UI'


def norm_ja(s):
    """検索用正規化：小文字化＋ひらがな→カタカナ変換"""
    if not s:
        return ''
    out = []
    for ch in s.lower():
        o = ord(ch)
        if 0x3041 <= o <= 0x3096:
            out.append(chr(o + 0x60))
        else:
            out.append(ch)
    return ''.join(out)


def ja_term(cat, val, default=None):
    """メタデータ用語（エリア・季節・時間帯・天気・分類など）を日本語化"""
    if not val:
        return '' if default is None else default
    return JA_TERMS.get(cat, {}).get(val, val if default is None else default)


def ja_region(val):
    if not val:
        return ''
    return JA_TERMS.get('region', {}).get(val, val)


def ja_rank(val):
    """レア度表記を日本語に正規化（绿→緑、炫彩→虹）"""
    if not val:
        return ''
    return JA_TERMS.get('rank', {}).get(val, val)


def ja_codex_name(r):
    """図鑑エントリの日本語名を取得（ID → 中国語名補完 → 元の名前）"""
    cid = (r.get('id') or '').lower()
    if cid and cid in ID2JA:
        return ID2JA[cid]
    cn = r.get('name') or ''
    if cn in JA_CODEX_CN:
        return JA_CODEX_CN[cn]
    return cn


def cn_name_of(key):
    """ゲーム ID から元の中国語名を取得（検索・詳細表示用）"""
    if not key:
        return ''
    return ID2CN.get(key) or CATEGORY_CN.get(key) or CN.get(key) or ''


def display_name(grp, key, raw):
    if key in ID2JA:
        return ID2JA[key]
    if key in JA_CAT:
        return JA_CAT[key]
    if key in ID2CN:
        return ID2CN[key]
    if key in CATEGORY_CN:
        return CATEGORY_CN[key]
    gmap = JA_TERMS.get('group_prefix') or {'2biobeach': '沿岸', '3fish': '魚類', '4insect': '昆虫', '2mol': '軟体'}
    gname = gmap.get(grp, '')
    ja = None
    for k, v in JA_CAT.items():
        if len(k) >= 4 and key.endswith(k):
            ja = v
            break
    if ja is None:
        for k, v in CN.items():
            if key == k or (len(k) >= 4 and key.endswith(k)):
                ja = JA_CAT.get(k, v)
                break
    label = ja or key
    return f'{label}' + (f'·{gname}' if gname else '')


# カテゴリ級 ID（図鑑は個別種、こちらは汎用コンテナ名）
CATEGORY_IDS = {
    'xia': '白', 'shufu': '白', 'luo': '白', 'bei': '白', 'haixing': '白',
    'haidan': '白', 'pangxie': '白', 'jijuxie': '白', 'longxia': '金',
    'smallshadow': '白', 'mediumshadow': '白', 'bigshadow': '紫',
    'hugeshadow': '金', 'specialshadow': '金',
    'xuechong': '白', 'mifeng': '紫', 'hudie': '紫', 'qingting': '紫',
    'huangchong': '白', 'woniu': '白', 'tanglang': '紫', 'bihu': '白',
}

# カテゴリ級中国語名（互換・検索用）
CATEGORY_CN = {
    'xia': '虾', 'shufu': '鼠妇', 'luo': '螺', 'bei': '贝', 'haixing': '海星',
    'haidan': '海胆', 'pangxie': '螃蟹', 'jijuxie': '寄居蟹', 'longxia': '龙虾',
    'smallshadow': '小鱼影', 'mediumshadow': '中鱼影', 'bigshadow': '大鱼影',
    'hugeshadow': '巨鱼影', 'specialshadow': '特殊鱼影',
    'xuechong': '雪虫', 'mifeng': '蜜蜂', 'hudie': '蝴蝶', 'qingting': '蜻蜓',
    'huangchong': '蝗虫', 'woniu': '蜗牛', 'tanglang': '螳螂', 'bihu': '壁虎',
}

# 中国語名 → 日本語名の逆引き（既存の中国語 history.json 互換表示用）
CN2JA = {}
for _k, _cn in CATEGORY_CN.items():
    if _k in JA_CAT:
        CN2JA[_cn] = JA_CAT[_k]
for _k, _cn in CN.items():
    if _k in JA_CAT:
        CN2JA[_cn] = JA_CAT[_k]
for _k, _cn in ID2CN.items():
    if _k in ID2JA:
        CN2JA[_cn] = ID2JA[_k]
CN2JA.update(JA_CODEX_CN)


def ja_name_from_any(name):
    """履歴などに保存された中国語名も日本語名に変換して表示"""
    if not name:
        return ''
    return CN2JA.get(name, name)


def rarity_of(key):
    """完全一致 ID → 日本語名／中国語名 → カテゴリ → 部分一致 → フォールバック"""
    k2 = key.lower()
    # 1) 完全一致（ゲーム ID）
    v = RARITY.get(k2)
    if v:
        return ja_rank(v)
    # 2) 日本語名・中国語名で検索（user_rarity.json のキーに対応）
    for nm_lookup in (ID2JA.get(k2), ID2CN.get(k2)):
        if nm_lookup:
            v = RARITY.get(nm_lookup)
            if v:
                return ja_rank(v)
            for k, vv in RARITY.items():
                if k == nm_lookup:
                    return ja_rank(vv)
    # 3) 既知カテゴリ（誤判定防止のため曖昧一致しない）
    if k2 in CATEGORY_IDS:
        return ja_rank(CATEGORY_IDS[k2])
    # 4) ID に既知種名が含まれる場合（例：huangqijinqiangyu に jinqiangyu）
    best = None
    for k, vv in RARITY.items():
        kk = k.lower()
        if len(kk) >= 5 and kk in k2:
            if best is None or len(kk) > len(best[0]):
                best = (kk, vv)
    if best:
        return ja_rank(best[1])
    # 5) ピンインキーワードによるフォールバック
    KW = [
        (('jinxiu', 'aolong', 'changmao', 'bowenlong'), '金'),
        (('hudie', 'feng', 'tiancan', 'qingting'), '紫'),
    ]
    for kws, rk in KW:
        if any(x in k2 for x in kws):
            return ja_rank(rk)
    return '白'


# ==================== 設定 ====================
CFG_FILE = os.path.join(HERE, 'config.json')
DEFAULT_CFG = {
    'theme': 'dark',            # dark / light / clear
    'alpha': 0.96,
    'show_id': False,
    'only_clone': True,
    'show_area': False,
    'only_codex': True,      # 図鑑収録の生物のみ表示
    'hotkey_enabled': True,
    'hotkey': {'type': 'key', 'vk': 0x2D, 'mods': 0},   # 初期値 Insert
    'region': 'すべて',
    'tray': True,
    'admin': True,
    'pos': None,
    'size': None,
}

CFG = dict(DEFAULT_CFG)


def load_cfg():
    global CFG
    try:
        if os.path.exists(CFG_FILE):
            d = json.load(open(CFG_FILE, encoding='utf-8'))
            for k, v in d.items():
                if not k.startswith('_'):
                    CFG[k] = v
    except Exception:
        pass
    CFG['region'] = ja_region(CFG.get('region', 'すべて')) or 'すべて'


def save_cfg():
    try:
        json.dump(CFG, open(CFG_FILE, 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
    except Exception:
        pass


load_cfg()


# ==================== テーマ ====================
THEMES = {
    'dark': {
        'bg': '#0d0f14', 'card': '#161a22', 'input': '#1c212b', 'line': '#252b36',
        'text': '#e6e9ef', 'muted': '#7a8494', 'dim': '#4d5563',
        'ok': '#34d399', 'bad': '#f87171', 'accent': '#a78bfa', 'accent_bg': '#2a2438', 'border': '#3a4252',
        'rowbg': '#0d0f14', 'title': 'ミグアシスタント',
    },
    'light': {
        'bg': '#f4f5f7', 'card': '#ffffff', 'input': '#eceef2', 'line': '#dfe3ea',
        'text': '#1a1d23', 'muted': '#6b7280', 'dim': '#9aa3b2',
        'ok': '#059669', 'bad': '#dc2626', 'accent': '#7c3aed', 'accent_bg': '#ede9fe', 'border': '#d3d8e2',
        'rowbg': '#f4f5f7', 'title': 'ミグアシスタント',
    },
    'clear': {
        'bg': '#0a0c11', 'card': '#12141b', 'input': '#0e1015', 'line': '#23242c',
        'text': '#f5f5fa', 'muted': '#a8a8b8', 'dim': '#6a6a7a',
        'ok': '#4ade80', 'bad': '#fb7185', 'accent': '#c4b5fd', 'accent_bg': '#2e2a3d', 'border': '#4a4a58',
        'rowbg': '#0e1015', 'title': 'ミグアシスタント',
    },
}
# 透過テーマ用カラーキー（現在はウィンドウ全体アルファを使用）
TRANS_KEY = '#010203'


# ==================== 履歴 ====================
HIST_FILE = os.path.join(HERE, 'history.json')


class History:
    """各生物の出現／消失イベントを記録"""

    def __init__(self, cap=800):
        self.cap = cap
        self.events = []          # [{t, name, rank, act, cnt}]
        self.stats = {}           # name -> {first, last, peak, rank, seen}
        self.dirty = False
        self.load()

    def load(self):
        try:
            if os.path.exists(HIST_FILE):
                d = json.load(open(HIST_FILE, encoding='utf-8'))
                self.events = d.get('events', [])[:self.cap]
                self.stats = d.get('stats', {})
        except Exception:
            pass

    def save(self):
        try:
            json.dump({'events': self.events[:self.cap], 'stats': self.stats},
                      open(HIST_FILE, 'w', encoding='utf-8'),
                      ensure_ascii=False, indent=1)
            self.dirty = False
        except Exception:
            pass

    def push(self, name, rank, act, cnt):
        now = time.time()
        ts = time.strftime('%H:%M:%S', time.localtime(now))
        self.events.insert(0, {'t': ts, 'ts': now, 'name': name, 'rank': rank,
                               'act': act, 'cnt': cnt})
        if len(self.events) > self.cap:
            del self.events[self.cap:]
        st = self.stats.setdefault(name, {'first': ts, 'last': ts, 'peak': 0,
                                          'rank': rank, 'seen': 0})
        st['last'] = ts
        st['rank'] = rank
        st['peak'] = max(st['peak'], cnt)
        st['seen'] = st.get('seen', 0) + 1
        self.dirty = True

    def top(self, n=60):
        """出現回数順の生物統計"""
        items = sorted(self.stats.items(), key=lambda kv: -kv[1].get('seen', 0))
        return items[:n]


# ==================== グローバルホットキー ====================
WM_HOTKEY = 0x0312
WM_XBUTTONDOWN = 0x020B
WH_MOUSE_LL = 14
XBUTTON1 = 0x0001
XBUTTON2 = 0x0002
MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN = 0x1, 0x2, 0x4, 0x8
PM_REMOVE = 0x0001

# よく使うキー名 -> 仮想キーコード
VK_NAMES = {
    'Insert': 0x2D, 'Delete': 0x2E, 'Home': 0x24, 'End': 0x23,
    'PageUp': 0x21, 'PageDown': 0x22, 'Pause': 0x13, 'ScrollLock': 0x91,
    'NumLock': 0x90, 'CapsLock': 0x14, 'Tab': 0x09, 'Space': 0x20,
    '`': 0xC0, '-': 0xBD, '=': 0xBB, '[': 0xDB, ']': 0xDD, '\\': 0xDC,
    ';': 0xBA, "'": 0xDE, ',': 0xBC, '.': 0xBE, '/': 0xBF,
}
for _i in range(1, 13):
    VK_NAMES['F%d' % _i] = 0x6F + _i
for _c in 'ABCDEFGHIJKLMNOPQRSTUVWXYZ':
    VK_NAMES[_c] = ord(_c)
for _d in '0123456789':
    VK_NAMES[_d] = ord(_d)

VK2NAME = {v: k for k, v in VK_NAMES.items()}


class MSG(ctypes.Structure):
    _fields_ = [('hwnd', ctypes.c_void_p), ('message', wt.UINT),
                ('wParam', ctypes.c_size_t), ('lParam', ctypes.c_ssize_t),
                ('time', wt.DWORD), ('pt_x', wt.LONG), ('pt_y', wt.LONG),
                ('lPrivate', wt.DWORD)]


class POINT(ctypes.Structure):
    _fields_ = [('x', wt.LONG), ('y', wt.LONG)]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [('pt', POINT), ('mouseData', wt.DWORD), ('flags', wt.DWORD),
                ('time', wt.DWORD), ('dwExtraInfo', ctypes.c_size_t)]


_HK = {'id': None, 'hook': None, 'thread': None, 'proc': None, 'btn': None}


def _unregister_hotkey():
    try:
        if _HK.get('stop'):
            _HK['stop'].set()
    except Exception:
        pass
    try:
        if _HK.get('id') is not None:
            ctypes.windll.user32.UnregisterHotKey(None, _HK['id'])
    except Exception:
        pass
    _HK['id'] = None
    try:
        if _HK.get('hook'):
            ctypes.windll.user32.UnhookWindowsHookEx(_HK['hook'])
    except Exception:
        pass
    _HK['hook'] = None


def register_hotkey(spec, callback):
    """spec: {'type':'key','vk':45,'mods':0} または {'type':'mouse','button':'x1'}
    キーボードホットキーは専用スレッドで登録・監視する"""
    _unregister_hotkey()
    if not spec:
        return False
    t = spec.get('type')
    if t == 'key':
        vk = int(spec.get('vk') or 0)
        mods = int(spec.get('mods') or 0)
        if not vk:
            return False
        _HK['spec'] = spec

        if _HK.get('stop'):
            try:
                _HK['stop'].set()
            except Exception:
                pass
        _HK['stop'] = threading.Event()
        stop_ev = _HK['stop']

        def run():
            u = ctypes.windll.user32
            u.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
            u.RegisterHotKey.restype = wt.BOOL
            ok = u.RegisterHotKey(None, 1, mods, vk)
            _HK['ok'] = bool(ok)
            if not ok:
                return
            _HK['id'] = 1
            msg = MSG()
            while not stop_ev.is_set():
                # PeekMessage でポーリング（GetMessage のブロックによる終了不可を回避）
                got = u.PeekMessageW(ctypes.byref(msg), None,
                                     WM_HOTKEY, WM_HOTKEY, PM_REMOVE)
                if got:
                    if msg.message == WM_HOTKEY and msg.wParam == 1:
                        try:
                            callback()
                        except Exception:
                            pass
                else:
                    time.sleep(0.03)
            u.UnregisterHotKey(None, 1)
            _HK['id'] = None

        th = threading.Thread(target=run, daemon=True)
        th.start()
        _HK['thread'] = th
        time.sleep(0.12)
        return bool(_HK.get('ok'))
    if t == 'mouse':
        btn = spec.get('button', 'x1')
        _HK['btn'] = btn
        return _start_mouse_hook(btn, callback)
    return False


def _start_mouse_hook(btn, callback):
    import threading
    u = ctypes.windll.user32
    k = ctypes.windll.kernel32
    HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int,
                                  ctypes.c_size_t, ctypes.c_ssize_t)
    want = XBUTTON1 if btn == 'x1' else XBUTTON2

    def proc(nCode, wParam, lParam):
        if nCode == 0 and wParam == WM_XBUTTONDOWN:
            try:
                info = ctypes.cast(lParam, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
                if (info.mouseData >> 16) & 0xFFFF == want:
                    callback()
            except Exception:
                pass
        return u.CallNextHookEx(None, nCode, wParam, lParam)

    def run():
        p = HOOKPROC(proc)
        _HK['proc'] = p
        h = u.SetWindowsHookExW(WH_MOUSE_LL, p, None, 0)
        if not h:
            return
        _HK['hook'] = h
        msg = MSG()
        while u.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            u.TranslateMessage(ctypes.byref(msg))
            u.DispatchMessageW(ctypes.byref(msg))
        u.UnhookWindowsHookEx(h)
        _HK['hook'] = None

    th = threading.Thread(target=run, daemon=True)
    th.start()
    _HK['thread'] = th
    return True


def poll_hotkey():
    """WM_HOTKEY メッセージのみ取得（他メッセージを奪わない）"""
    hit = 0
    try:
        u = ctypes.windll.user32
        msg = MSG()
        # WM_HOTKEY のみ受信
        while u.PeekMessageW(ctypes.byref(msg), None,
                             WM_HOTKEY, WM_HOTKEY, PM_REMOVE):
            if msg.wParam == 1:
                hit += 1
    except Exception:
        pass
    return hit


def hotkey_label(spec):
    if not spec:
        return '未設定'
    if spec.get('type') == 'mouse':
        return 'マウスサイドボタン1' if spec.get('button') == 'x1' else 'マウスサイドボタン2'
    vk = int(spec.get('vk') or 0)
    return VK2NAME.get(vk, 'VK_%d' % vk)


# ==================== ウィンドウユーティリティ ====================
def get_hwnd(tk_root):
    try:
        return ctypes.windll.user32.GetParent(tk_root.winfo_id()) or tk_root.winfo_id()
    except Exception:
        return tk_root.winfo_id()


def ensure_admin():
    """既定で管理者権限起動。非管理者時は自動昇格を試みる"""
    try:
        if ctypes.windll.shell32.IsUserAnAdmin():
            return True
    except Exception:
        return True
    if '--no-elevate' in sys.argv:
        return False
    try:
        params = ' '.join(f'"{a}"' for a in sys.argv[1:] if a != '--no-elevate')
        exe = sys.executable
        script = os.path.abspath(__file__)
        if getattr(sys, 'frozen', False):
            ret = ctypes.windll.shell32.ShellExecuteW(None, 'runas', exe, params, None, 1)
        else:
            ret = ctypes.windll.shell32.ShellExecuteW(None, 'runas', exe,
                                                     f'"{script}" {params}', None, 1)
        return ret > 32
    except Exception:
        return False


def main():
    preview = '--preview' in sys.argv
    selftest = '--selftest' in sys.argv

    # 管理者権限への自動昇格（既定オン）
    if CFG.get('admin', True) and not preview and not selftest:
        try:
            is_adm = ctypes.windll.shell32.IsUserAnAdmin()
        except Exception:
            is_adm = True
        if not is_adm and '--no-elevate' not in sys.argv:
            if ensure_admin():
                return 0          # 新プロセスで再起動済み
            # 昇格が拒否された場合は通常権限で続行（OpenProcess 時に案内）

    pid = find_pid()
    if pid is None and not preview:
        print("PetitPlanet.exe が見つかりません")
        return 1
    h = None
    vt = None
    if not preview:
        print(f"[1] PID={pid}")
        h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if not h:
            print("    [!] 管理者権限が必要です")
            return 2
        mods = enum_modules(h)
        up = next(((b, s) for n, b, s in mods if n.lower() == 'unityplayer.dll'), None)
        print("[2] vtable テーブルを構築中…")
        vt = build_vtable_set(h, up[0])

    import tkinter as tk
    from tkinter import ttk

    # ttk テーマ設定（rebuild ごとに再適用）
    def style_ttk(t):
        st = ttk.Style()
        try:
            st.theme_use('clam')
        except Exception:
            pass
        st.configure('TCombobox',
                     fieldbackground=t['card'], background=t['card'],
                     foreground=t['text'], arrowcolor=t['muted'],
                     bordercolor=t['border'], lightcolor=t['border'],
                     darkcolor=t['border'], insertcolor=t['text'],
                     selectbackground=t['card'], selectforeground=t['text'],
                     relief='flat', borderwidth=1, padding=2)
        st.map('TCombobox',
               fieldbackground=[('readonly', t['card']), ('active', t['card'])],
               background=[('readonly', t['card']), ('active', t['card'])],
               foreground=[('readonly', t['text'])],
               bordercolor=[('focus', t['accent']), ('!focus', t['border'])],
               lightcolor=[('focus', t['accent']), ('!focus', t['border'])],
               darkcolor=[('focus', t['accent']), ('!focus', t['border'])],
               arrowcolor=[('active', t['accent']), ('!active', t['muted'])])
        for opt, val in (
            ('*TCombobox*Listbox.background', t['card']),
            ('*TCombobox*Listbox.foreground', t['text']),
            ('*TCombobox*Listbox.selectBackground', t['accent_bg']),
            ('*TCombobox*Listbox.selectForeground', t['accent']),
            ('*TCombobox*Listbox.borderWidth', 0),
        ):
            try:
                root.option_add(opt, val)
            except Exception:
                pass

    print(f"[3] レア度 {len(RARITY)} 件 / 日本語名 {len(ID2JA)} 件 / 中国語名 {len(ID2CN)} 件 / エリア {len(ID2AREA)} 件")
    if not RARITY:
        print("    [!] rarities.json が未読み込みまたは空です")

    HIST = History()

    root = tk.Tk()
    root.title("ミグアシスタント")
    root.attributes('-topmost', True)
    root.overrideredirect(True)
    W, H = 430, 660
    if CFG.get('size'):
        try:
            W, H = int(CFG['size'][0]), int(CFG['size'][1])
            W = max(340, W)
            H = max(320, H)
        except Exception:
            W, H = 430, 660
    if CFG.get('pos'):
        px, py = CFG['pos']
    else:
        px, py = max(0, root.winfo_screenwidth() - W - 60), 80
    root.geometry(f"{W}x{H}+{px}+{py}")

    # 既定の枠線をグローバルで無効化
    for _pat in ('*Label.borderWidth', '*Label.highlightThickness',
                 '*Checkbutton.borderWidth', '*Checkbutton.highlightThickness',
                 '*Radiobutton.borderWidth', '*Radiobutton.highlightThickness',
                 '*Scale.borderWidth', '*Scale.highlightThickness',
                 '*Frame.borderWidth', '*Frame.highlightThickness',
                 '*Canvas.borderWidth', '*Entry.borderWidth',
                 '*Combobox.borderWidth'):
        try:
            root.option_add(_pat, 0)
        except Exception:
            pass

    U = {}                      # ウィジェット参照
    T = {}                      # 現在のテーマ
    # ---------- 角丸 ----------
    def apply_round(radius=14):
        try:
            root.update_idletasks()
            hwnd = get_hwnd(root)
            ww, hh = root.winfo_width(), root.winfo_height()
            r = ctypes.windll.gdi32.CreateRoundRectRgn(0, 0, ww + 1, hh + 1, radius, radius)
            ctypes.windll.user32.SetWindowRgn(hwnd, r, True)
        except Exception:
            pass

    # ---------- ドラッグ移動 ----------
    def start_move(e):
        root._dx, root._dy = e.x_root - root.winfo_x(), e.y_root - root.winfo_y()

    def do_move(e):
        nx, ny = e.x_root - root._dx, e.y_root - root._dy
        root.geometry(f"+{nx}+{ny}")
        CFG['pos'] = [nx, ny]

    def on_release(e):
        save_cfg()

    # ---------- テーマ ----------
    def _hex2rgb(h):
        h = h.lstrip('#')
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

    def _mix(c1, c2, t):
        """c1 をベースに c2 へ補間（t=0→c1, t=1→c2）"""
        t = max(0.0, min(1.0, t))
        r1, g1, b1 = _hex2rgb(c1)
        r2, g2, b2 = _hex2rgb(c2)
        return '#%02x%02x%02x' % (int(r1 + (r2 - r1) * t),
                                  int(g1 + (g2 - g1) * t),
                                  int(b1 + (b2 - b1) * t))

    def theme():
        return dict(THEMES.get(CFG.get('theme', 'dark'), THEMES['dark']))

    def apply_alpha():
        """ウィンドウ全体の透過度を適用"""
        try:
            root.attributes('-transparentcolor', '')
        except Exception:
            pass
        a = CFG.get('alpha', 0.96)
        if CFG.get('theme') == 'clear':
            a = min(a, 0.72)
        try:
            root.attributes('-alpha', a)
        except Exception:
            pass

    # ---------- UI の構築／再構築 ----------
    def rebuild():
        cur_tab = U.get('tab', 'live')
        # 旧タイマーを停止して重複スケジュールを防止
        if state.get('after'):
            try:
                root.after_cancel(state['after'])
            except Exception:
                pass
            state['after'] = None
        for w in root.winfo_children():
            w.destroy()
        U.clear()
        T.clear()
        T.update(theme())
        root.configure(bg=T['bg'], bd=0, highlightthickness=0)
        style_ttk(T)
        apply_alpha()
        build_ui()
        apply_round()
        show_tab(cur_tab)
        # テーマ切替時の空表示を防ぐため前回データで即再描画
        if state.get('known') is not None:
            _m = state.get('meta', (0, 0, 0))
            render_list(state['known'], sum(state['known'].values()),
                        _m[0], _m[1], _m[2], state.get('prev_render'))
        state['after'] = root.after(700, tick)

    # ---------- タブ切替 ----------
    def show_tab(name):
        U['tab'] = name
        for k, f in U['pages'].items():
            if k == name:
                f.pack(fill='both', expand=True, padx=12, pady=(6, 2))
            else:
                f.pack_forget()
        for k, b in U['tabbtns'].items():
            on = (k == name)
            b.config(bg=T['accent_bg'] if on else T['bg'],
                     fg=T['accent'] if on else T['muted'])
        if name == 'hist':
            refresh_hist()
        elif name == 'codex':
            refresh_codex()

    def refresh_hist():
        if 'hist_box' not in U:
            return
        box = U['hist_box']
        for w in box.winfo_children():
            w.destroy()
        flt = U['hist_filter'].get()
        rows = [ev for ev in HIST.events
                if flt == 'すべて' or ja_rank(ev.get('rank')) == flt]
        total = len(rows)
        per = 16
        off = min(state.get('scroll_hist', 0), max(0, total - per))
        state['scroll_hist'] = max(0, off)
        for ev in rows[off:off + per]:
            row = tk.Frame(box, bg=T['rowbg'])
            row.pack(fill='x')
            rk = ja_rank(ev.get('rank', ''))
            col = rcol(rk, CFG.get('theme', 'dark'))
            up_ = ev['act'] == '＋'
            tk.Label(row, text=ev['t'], bg=T['rowbg'], fg=T['dim'],
                     font=('Consolas', 8)).pack(side='left')
            tk.Label(row, text=ev['act'], bg=T['rowbg'],
                     fg=T['ok'] if up_ else T['bad'],
                     font=(UI_FONT, 8, 'bold')).pack(side='left', padx=(6, 4))
            tk.Label(row, text=ja_name_from_any(ev['name']), bg=T['rowbg'], fg=col,
                     font=(UI_FONT, 9), anchor='w').pack(side='left', fill='x', expand=True)
            tk.Label(row, text=rk, bg=T['rowbg'], fg=col,
                     font=(UI_FONT, 8, 'bold')).pack(side='right')
            tk.Label(row, text=f"×{ev.get('cnt', 0)}", bg=T['rowbg'], fg=T['muted'],
                     font=('Consolas', 8)).pack(side='right', padx=(0, 6))
        if not total:
            tk.Label(box, text='記録がありません', bg=T['bg'], fg=T['dim'],
                     font=(UI_FONT, 9)).pack(pady=30)
        elif 'hist_pos' in U:
            U['hist_pos'].config(text=f'{off + 1}-{min(off + per, total)} / {total}')

    # ---------- メイン UI 構築 ----------
    def build_ui():
        # 背景フレーム（Tk 既定のグレーが透けるのを防止）
        bgf = tk.Frame(root, bg=T['bg'], bd=0, highlightthickness=0)
        bgf.place(x=0, y=0, relwidth=1, relheight=1)
        bgf.lower()
        U['bgframe'] = bgf

        # タイトルバー
        tbar = tk.Frame(root, bg=T['bg'], height=44)
        tbar.pack(fill='x')
        tbar.pack_propagate(False)
        logo = tk.Label(tbar, text='◈', bg=T['bg'], fg=T['accent'],
                        font=(UI_FONT, 13, 'bold'))
        logo.pack(side='left', padx=(14, 6))
        ttl = tk.Label(tbar, text='ミグアシスタント', bg=T['bg'], fg=T['text'],
                       font=(UI_FONT, 11, 'bold'))
        ttl.pack(side='left')

        # ---- ツールチップ ----
        tip = {'win': None}

        def show_tip(widget, text):
            hide_tip()
            try:
                x = widget.winfo_rootx() - 6
                y = widget.winfo_rooty() + widget.winfo_height() + 4
            except Exception:
                return
            w = tk.Toplevel(root)
            w.overrideredirect(True)
            try:
                w.wm_title('')
            except Exception:
                pass
            try:
                w.wm_attributes('-toolwindow', True)
            except Exception:
                pass
            w.attributes('-topmost', True)
            try:
                w.attributes('-alpha', 0.96)
            except Exception:
                pass
            w.configure(bg=T['border'])
            tk.Label(w, text=text, bg=T['card'], fg=T['text'],
                     font=(UI_FONT, 8), padx=7, pady=3).pack(padx=1, pady=1)
            w.update_idletasks()
            need = w.winfo_width()
            if x + need > root.winfo_screenwidth():
                x = root.winfo_screenwidth() - need - 8
            w.geometry(f'+{max(0, x)}+{y}')
            tip['win'] = w

        def hide_tip(e=None):
            if tip['win'] is not None:
                try:
                    tip['win'].destroy()
                except Exception:
                    pass
                tip['win'] = None

        def bind_tip(widget, text):
            widget.bind('<Enter>', lambda e: show_tip(widget, text), add='+')
            widget.bind('<Leave>', lambda e: hide_tip(), add='+')
            widget.bind('<Button-1>', lambda e: hide_tip(), add='+')

        close = tk.Label(tbar, text='✕', bg=T['bg'], fg=T['dim'],
                         font=(UI_FONT, 11), cursor='hand2', padx=12)
        close.pack(side='right')
        close.bind('<Button-1>', lambda e: on_close())
        close.bind('<Enter>', lambda e: close.config(fg=T['bad']), add='+')
        close.bind('<Leave>', lambda e: close.config(fg=T['dim']), add='+')

        mini = tk.Label(tbar, text='—', bg=T['bg'], fg=T['dim'],
                        font=(UI_FONT, 11), cursor='hand2', padx=8)
        mini.pack(side='right')
        mini.bind('<Button-1>', lambda e: to_tray())
        mini.bind('<Enter>', lambda e: mini.config(fg=T['text']), add='+')
        mini.bind('<Leave>', lambda e: mini.config(fg=T['dim']), add='+')

        pin = tk.Label(tbar, text='◉', bg=T['bg'],
                       fg=T['accent'] if root.attributes('-topmost') else T['dim'],
                       font=(UI_FONT, 9), cursor='hand2', padx=8)
        pin.pack(side='right')

        def toggle_top(e=None):
            v = not bool(root.attributes('-topmost'))
            root.attributes('-topmost', v)
            pin.config(fg=T['accent'] if v else T['dim'])

        pin.bind('<Button-1>', toggle_top)
        pin.bind('<Enter>', lambda e: pin.config(bg=T['card']), add='+')
        pin.bind('<Leave>', lambda e: pin.config(bg=T['bg']), add='+')

        bind_tip(pin, '最前面表示：ゲーム画面の上に常に表示')
        bind_tip(mini, 'トレイに最小化')
        bind_tip(close, '閉じる')

        for w in (tbar, logo, ttl):
            w.bind('<Button-1>', start_move)
            w.bind('<B1-Motion>', do_move)
            w.bind('<ButtonRelease-1>', on_release)

        # タブバー
        tabbar = tk.Frame(root, bg=T['bg'])
        tabbar.pack(fill='x', padx=12, pady=(0, 2))
        U['tabbtns'] = {}
        for key, label in (('live', 'リアルタイム'), ('hist', '履歴'), ('codex', '図鑑'), ('cfg', '設定')):
            b = tk.Label(tabbar, text=label, bg=T['bg'], fg=T['muted'],
                         font=(UI_FONT, 9), padx=12, pady=4, cursor='hand2')
            b.pack(side='left', padx=(0, 4))
            b.bind('<Button-1>', lambda e, k=key: show_tab(k))
            U['tabbtns'][key] = b

        tk.Frame(root, bg=T['line'], height=1).pack(fill='x', padx=12)

        U['pages'] = {}
        pages = tk.Frame(root, bg=T['bg'])
        pages.pack(fill='both', expand=True)
        for key in ('live', 'hist', 'codex', 'cfg'):
            U['pages'][key] = tk.Frame(pages, bg=T['bg'])

        build_live(U['pages']['live'])
        build_hist(U['pages']['hist'])
        build_codex(U['pages']['codex'])
        build_cfg(U['pages']['cfg'])

        # ステータスバー
        tk.Frame(root, bg=T['line'], height=1).pack(fill='x', padx=12)
        stat = tk.Label(root, text='メモリをスキャン中…', bg=T['bg'], fg=T['dim'],
                        font=(UI_FONT, 7), anchor='w')
        stat.pack(fill='x', padx=14, pady=(4, 7))
        U['stat'] = stat



    # ---------- リアルタイムタブ ----------
    def build_live(p):
        cards = tk.Frame(p, bg=T['bg'])
        cards.pack(fill='x', pady=(2, 8))

        def mk_card(parent, title, color, last=False):
            f = tk.Frame(parent, bg=T['card'], highlightbackground=T['border'],
                         highlightthickness=1)
            f.pack(side='left', fill='x', expand=True,
                   padx=(0, 0 if last else 6))
            val = tk.Label(f, text='—', bg=T['card'], fg=color,
                           font=('Consolas', 16, 'bold'))
            val.pack(anchor='w', padx=10, pady=(6, 0))
            tk.Label(f, text=title, bg=T['card'], fg=T['muted'],
                     font=(UI_FONT, 8)).pack(anchor='w', padx=10, pady=(0, 6))
            return val

        U['v_live'] = mk_card(cards, '出現中の生物', T['text'])
        U['v_kind'] = mk_card(cards, '種類数', T['accent'])
        U['v_show'] = mk_card(cards, '表示中', T['ok'], last=True)
        # クリックで並び替え順を切替
        _sort_names = ['レア度', '数量', '名前']
        U['sort_lbl'] = tk.Label(cards, text='', bg=T['bg'], fg=T['dim'],
                                 font=(UI_FONT, 7))

        def cycle_sort(e=None):
            state['sort_mode'] = (state.get('sort_mode', 0) + 1) % 3
            U['sort_lbl'].config(text='並び替え：' + _sort_names[state['sort_mode']])
            if state.get('known') is not None:
                _m = state.get('meta', (0, 0, 0))
                render_list(state['known'], sum(state['known'].values()),
                            _m[0], _m[1], _m[2], state.get('prev_render'))

        for _w in (U['v_show'].master, U['v_show']):
            try:
                _w.configure(cursor='hand2')
                _w.bind('<Button-1>', cycle_sort)
            except Exception:
                pass

        # 検索バー
        sbar = tk.Frame(p, bg=T['input'], height=32, highlightbackground=T['border'],
                        highlightthickness=1)
        sbar.pack(fill='x')
        sbar.pack_propagate(False)
        tk.Label(sbar, text='⌕', bg=T['input'], fg=T['dim'],
                 font=(UI_FONT, 12)).pack(side='left', padx=(9, 4))
        U['search'] = tk.StringVar()
        e = tk.Entry(sbar, textvariable=U['search'], bg=T['input'], fg=T['text'],
                     insertbackground=T['accent'], relief='flat', bd=0,
                     font=(UI_FONT, 9))
        e.pack(side='left', fill='both', expand=True, pady=6)
        e.bind('<Escape>', lambda ev: U['search'].set(''))
        tk.Label(sbar, text='ESC', bg=T['input'], fg=T['dim'],
                 font=(UI_FONT, 7)).pack(side='right', padx=8)

        # フィルターバー
        fbar = tk.Frame(p, bg=T['bg'])
        fbar.pack(fill='x', pady=(8, 6))
        U['filter'] = {'rank': 'すべて'}
        U['buttons'] = []

        def mk_rank_btn(parent, text, val):
            def cmd():
                U['filter']['rank'] = val
                for b, v in U['buttons']:
                    on = (v == val)
                    b.config(bg=T['accent_bg'] if on else T['card'],
                             fg=T['accent'] if on else T['muted'])
            b = tk.Label(parent, text=text, bg=T['card'], fg=T['muted'],
                         font=(UI_FONT, 8), padx=8, pady=3, cursor='hand2',
                         highlightbackground=T['border'], highlightthickness=1)
            b.pack(side='left', padx=(0, 4))
            b.bind('<Button-1>', lambda e: cmd())
            return (b, val)

        for label, val in (('すべて', 'すべて'), ('金', '金'), ('紫', '紫'), ('白', '白')):
            U['buttons'].append(mk_rank_btn(fbar, label, val))
        U['buttons'][0][0].config(bg=T['accent_bg'], fg=T['accent'])

        # エリアドロップダウン
        regions = ['すべて'] + sorted({ja_region(v) for v in ID2AREA.values() if v})
        U['region'] = tk.StringVar(value=ja_region(CFG.get('region', 'すべて')) or 'すべて')
        cb = ttk.Combobox(fbar, textvariable=U['region'], values=regions,
                          width=13, state='readonly', font=(UI_FONT, 8))
        cb.pack(side='right')
        cb.bind('<<ComboboxSelected>>', lambda e: (CFG.update(region=U['region'].get()), save_cfg()))
        cb.bind('<MouseWheel>', lambda e: 'break')

        # リスト本体
        body = tk.Frame(p, bg=T['rowbg'])
        body.pack(fill='both', expand=True, pady=(0, 2))
        U['live_body'] = body
        U['ROWS'] = []
        for _ in range(22):
            r = tk.Frame(body, bg=T['rowbg'], height=25)
            r.pack_propagate(False)
            bar = tk.Frame(r, bg=T['dim'], width=2)
            bar.pack(side='left', fill='y', pady=5)
            rar = tk.Label(r, text='', bg=T['rowbg'], fg=T['dim'],
                           font=(UI_FONT, 8, 'bold'), width=2, anchor='w')
            rar.pack(side='left', padx=(7, 0))
            nm = tk.Label(r, text='', bg=T['rowbg'], fg=T['text'],
                          font=(UI_FONT, 9), anchor='w')
            nm.pack(side='left', fill='x', expand=True, padx=(4, 0))
            num = tk.Label(r, text='', bg=T['rowbg'], fg=T['dim'], font=('Consolas', 9))
            num.pack(side='right', padx=(0, 2))
            idx = len(U['ROWS'])
            for _w in (r, bar, rar, nm, num):
                _w.bind('<Button-1>', lambda e, i=idx: show_detail(i))
            U['ROWS'].append((r, bar, rar, nm, num))

    # ---------- 履歴タブ ----------
    def build_hist(p):
        top = tk.Frame(p, bg=T['bg'])
        top.pack(fill='x', pady=(2, 6))
        U['hist_filter'] = tk.StringVar(value='すべて')
        cb = ttk.Combobox(top, textvariable=U['hist_filter'],
                          values=['すべて', '金', '紫', '白'], width=8,
                          state='readonly', font=(UI_FONT, 8))
        cb.pack(side='left')
        cb.bind('<<ComboboxSelected>>', lambda e: refresh_hist())

        def clear():
            HIST.events.clear()
            HIST.stats.clear()
            HIST.save()
            refresh_hist()
        cl = tk.Label(top, text='クリア', bg=T['card'], fg=T['muted'],
                      font=(UI_FONT, 8), padx=10, pady=3, cursor='hand2',
                      highlightbackground=T['border'], highlightthickness=1)
        cl.pack(side='right')
        cl.bind('<Button-1>', lambda e: clear())

        def export():
            try:
                fn = os.path.join(HERE, time.strftime('history_%Y%m%d_%H%M%S.csv'))
                with open(fn, 'w', encoding='utf-8-sig') as f:
                    f.write('時刻,アクション,名前,レア度,数量\n')
                    for ev in HIST.events:
                        f.write(f"{ev['t']},{ev['act']},{ja_name_from_any(ev['name'])},"
                                f"{ja_rank(ev.get('rank',''))},{ev.get('cnt',0)}\n")
            except Exception:
                pass
        ex = tk.Label(top, text='CSV出力', bg=T['card'], fg=T['muted'],
                      font=(UI_FONT, 8), padx=10, pady=3, cursor='hand2',
                      highlightbackground=T['border'], highlightthickness=1)
        ex.pack(side='right', padx=(0, 6))
        ex.bind('<Button-1>', lambda e: export())

        U['hist_box'] = tk.Frame(p, bg=T['rowbg'])
        U['hist_box'].pack(fill='both', expand=True)

    # ---------- 図鑑タブ ----------
    _ICON_CACHE = {}

    def _icon_photo(key, size=84):
        """アイコンを読み込んでキャッシュ"""
        tag = (key, size)
        if tag in _ICON_CACHE:
            return _ICON_CACHE[tag]
        fn = ICONS.get(key)
        if not fn:
            return None
        path = os.path.join(ICON_DIR, 'Texture2D', fn)
        if not os.path.exists(path):
            path = os.path.join(ICON_DIR, fn)
        if not os.path.exists(path):
            return None
        try:
            from PIL import Image, ImageTk
            im = Image.open(path).convert('RGBA')
            im = im.resize((size, size), Image.LANCZOS)
            ph = ImageTk.PhotoImage(im)
            _ICON_CACHE[tag] = ph
            return ph
        except Exception:
            return None

    def build_codex(p):
        # ── 検索バー ──
        sbar = tk.Frame(p, bg=T['input'], height=32,
                        highlightbackground=T['border'], highlightthickness=1)
        sbar.pack(fill='x', pady=(2, 6))
        sbar.pack_propagate(False)
        tk.Label(sbar, text='⌕', bg=T['input'], fg=T['dim'],
                 font=(UI_FONT, 12)).pack(side='left', padx=(9, 4))
        U['codex_search'] = tk.StringVar()
        ent = tk.Entry(sbar, textvariable=U['codex_search'], bg=T['input'], fg=T['text'],
                       insertbackground=T['accent'], relief='flat', bd=0,
                       font=(UI_FONT, 9))
        ent.pack(side='left', fill='both', expand=True, pady=6)
        ent.bind('<KeyRelease>', lambda e: refresh_codex())
        ent.bind('<Escape>', lambda e: (U['codex_search'].set(''), refresh_codex()))

        # ── グループ選択 ──
        top = tk.Frame(p, bg=T['bg'])
        top.pack(fill='x', pady=(0, 4))

        from collections import Counter as _C
        _cnt = _C(ja_term('group', r.get('group') or '未分组') for r in CODEX)
        groups = ['すべて'] + [g for g, _ in _cnt.most_common()]
        U['codex_groups'] = groups

        tk.Label(top, text='グループ', bg=T['bg'], fg=T['dim'],
                 font=(UI_FONT, 7)).pack(side='left', padx=(0, 5))
        U['codex_group'] = tk.StringVar(value='すべて')
        cb = ttk.Combobox(top, textvariable=U['codex_group'], values=groups,
                          width=22, state='readonly', font=(UI_FONT, 8))
        cb.pack(side='left')
        cb.bind('<<ComboboxSelected>>', lambda e: refresh_codex())
        cb.bind('<MouseWheel>', lambda e: 'break')   # ホイールによる誤変更を防止

        U['codex_pos'] = tk.Label(top, text='', bg=T['bg'], fg=T['dim'],
                                  font=('Consolas', 7))
        U['codex_pos'].pack(side='right')

        # ── 4 つの属性フィルター ──
        frow = tk.Frame(p, bg=T['bg'])
        frow.pack(fill='x', pady=(0, 6))

        def _vals(key):
            vs = sorted({ja_term(key, (r.get(key) or '').strip())
                         for r in CODEX if (r.get(key) or '').strip()})
            return ['すべて'] + vs

        U['codex_filters'] = {}
        for key, hint in (('region', 'エリア'), ('season', '季節'),
                          ('time', '時間帯'), ('weather', '天気')):
            col = tk.Frame(frow, bg=T['bg'])
            col.pack(side='left', fill='x', expand=True, padx=(0, 3))
            tk.Label(col, text=hint, bg=T['bg'], fg=T['dim'],
                     font=(UI_FONT, 7), anchor='w').pack(fill='x')
            var = tk.StringVar(value='すべて')
            bx = ttk.Combobox(col, textvariable=var, values=_vals(key),
                              width=6, state='readonly', font=(UI_FONT, 7))
            bx.pack(fill='x')
            bx.bind('<<ComboboxSelected>>', lambda e: refresh_codex())
            bx.bind('<MouseWheel>', lambda e: 'break')   # ホイールによる誤変更を防止
            U['codex_filters'][key] = var

        # ── Canvas 連続スクロール ──
        wrap = tk.Frame(p, bg=T['bg'])
        wrap.pack(fill='both', expand=True)
        canv = tk.Canvas(wrap, bg=T['bg'], highlightthickness=0, bd=0,
                         yscrollincrement=56)
        canv.pack(fill='both', expand=True)
        inner = tk.Frame(canv, bg=T['bg'])
        win = canv.create_window((0, 0), window=inner, anchor='nw')

        U['codex_canvas'] = canv
        U['codex_inner'] = inner
        U['codex_win'] = win

        def cw(e):
            _codex_wheel(e.delta)
            return 'break'
        canv.bind('<MouseWheel>', cw)
        inner.bind('<MouseWheel>', cw)

        def on_conf(e):
            canv.configure(scrollregion=(0, 0, max(1, canv.winfo_width()),
                                         inner.winfo_reqheight()))
        inner.bind('<Configure>', on_conf)
        canv.bind('<Configure>', lambda e: canv.itemconfig(win, width=e.width))

    def _codex_wheel(delta):
        canv = U.get('codex_canvas')
        if canv is None:
            return
        steps = -int(delta / 120) if abs(delta) >= 120 else (-1 if delta > 0 else 1)
        canv.yview_scroll(steps, 'units')

    def refresh_codex():
        inner = U.get('codex_inner')
        if inner is None:
            return
        for w in inner.winfo_children():
            w.destroy()
        state['codex_cell_of'] = {}

        q = U['codex_search'].get().strip().lower()
        nq = norm_ja(q)
        gname = U['codex_group'].get()

        items = list(CODEX)
        if gname and gname != 'すべて':
            items = [r for r in items
                     if ja_term('group', r.get('group') or '未分组') == gname]
        for key, var in (U.get('codex_filters') or {}).items():
            val = var.get()
            if val and val != 'すべて':
                items = [r for r in items
                         if val in ja_term(key, r.get(key) or '')]
        if q:
            def _match_codex(r):
                ja_nm = ja_codex_name(r)
                cn_nm = r.get('name') or ''
                rid = (r.get('id') or '').lower()
                rpy = (r.get('py') or '').lower()
                grp_cn = (r.get('group') or '').lower()
                grp_ja = ja_term('group', r.get('group') or '')
                reg_cn = (r.get('region') or '').lower()
                reg_ja = ja_region(r.get('region') or '')
                plc_ja = ja_term('place', r.get('place') or '')
                return (nq in norm_ja(ja_nm)
                        or q in cn_nm.lower()
                        or q in rid or q in rpy
                        or nq in norm_ja(grp_ja) or q in grp_cn
                        or nq in norm_ja(reg_ja) or q in reg_cn
                        or nq in norm_ja(plc_ja))
            items = [r for r in items if _match_codex(r)]

        state['codex_view'] = items
        total = len(items)
        # 一度に最大 72 件（24 行）を描画し、UI の重さを防止
        LIMIT = 72
        render_items = items[:LIMIT]
        truncated = total > LIMIT

        for c in range(3):
            inner.grid_columnconfigure(c, weight=1, uniform='cell')

        for i, r in enumerate(render_items):
            row_i, col_i = divmod(i, 3)
            col = rcol(r['rank'], CFG.get('theme', 'dark'))
            ja_nm = ja_codex_name(r)
            is_seen = (ja_nm in HIST.stats) or (r['name'] in HIST.stats)

            cell = tk.Frame(inner, bg=T['card'],
                            highlightbackground=col if is_seen else T['border'],
                            highlightthickness=1)
            cell.grid(row=row_i, column=col_i, padx=3, pady=3, sticky='nsew')
            state.setdefault('codex_cell_of', {})[ja_nm] = cell

            ph = _icon_photo(r.get('id', ''), 84)
            holder = tk.Frame(cell, bg=T['card'], height=88, width=88)
            holder.pack(pady=(7, 3))
            holder.pack_propagate(False)
            if ph:
                lb = tk.Label(holder, image=ph, bg=T['card'])
                lb.pack(fill='both', expand=True)
                U.setdefault('icon_refs', []).append(ph)
            else:
                tk.Label(holder, text='?', bg=T['card'], fg=T['dim'],
                         font=('Consolas', 18, 'bold')).pack(fill='both', expand=True)

            tk.Label(cell, text=ja_nm, bg=T['card'], fg=col,
                     font=(UI_FONT, 9, 'bold'), wraplength=118,
                     justify='center').pack(padx=2, pady=(0, 6))

            def _bind_rec(w, rr):
                try:
                    w.configure(cursor='hand2')
                    w.bind('<Button-1>', lambda e, r0=rr: show_codex_detail(r0))
                    w.bind('<MouseWheel>', lambda e: (_codex_wheel(e.delta), 'break')[1])
                except Exception:
                    pass
                for ch in w.winfo_children():
                    _bind_rec(ch, rr)
            _bind_rec(cell, r)

        if not total:
            tk.Label(inner, text='一致する生物が見つかりません', bg=T['bg'], fg=T['dim'],
                     font=(UI_FONT, 9)).grid(row=0, column=0, columnspan=3, pady=40)
            U['codex_pos'].config(text='0 / 0')
        else:
            _seen = sum(1 for r in CODEX
                        if ja_codex_name(r) in HIST.stats or r['name'] in HIST.stats)
            _tip = f'全 {total} 種 · 発見済み {_seen}'
            if truncated:
                _tip += f' · 上位 {LIMIT} 件（絞込推奨）'
            U['codex_pos'].config(text=_tip)

        inner.update_idletasks()
        canv = U.get('codex_canvas')
        if canv:
            h_req = inner.winfo_reqheight()
            canv.configure(scrollregion=(0, 0, max(1, canv.winfo_width()), h_req))
            canv.yview_moveto(0)

    def show_codex_detail(r):
        """詳細ポップアップ：左にアイコン、右に名前と出現情報"""
        prev_w = state.get('codex_win')
        if prev_w is not None:
            try:
                prev_w.destroy()
            except Exception:
                pass
            state['codex_win'] = None
        w = tk.Toplevel(root)
        state['codex_win'] = w
        w.overrideredirect(True)
        try:
            w.wm_title('')
            w.wm_attributes('-toolwindow', True)
        except Exception:
            pass
        w.attributes('-topmost', True)
        w.configure(bg=T['border'])

        box = tk.Frame(w, bg=T['card'])
        box.pack(padx=1, pady=1)

        body = tk.Frame(box, bg=T['card'])
        body.pack(padx=18, pady=(18, 8))

        # 左：アイコン
        left = tk.Frame(body, bg=T['input'], width=136, height=136,
                        highlightbackground=T['border'], highlightthickness=1)
        left.pack(side='left', anchor='n')
        left.pack_propagate(False)
        ph = _icon_photo(r.get('id', ''), 128)
        if ph:
            lb = tk.Label(left, image=ph, bg=T['input'])
            lb.pack(fill='both', expand=True)
            U.setdefault('icon_refs', []).append(ph)
        else:
            tk.Label(left, text='?', bg=T['input'], fg=T['dim'],
                     font=('Consolas', 24, 'bold')).pack(fill='both', expand=True)

        # 右：詳細情報
        right = tk.Frame(body, bg=T['card'])
        right.pack(side='left', fill='both', expand=True, padx=(14, 0))

        rk = ja_rank(r['rank'])
        col = rcol(rk, CFG.get('theme', 'dark'))
        ja_nm = ja_codex_name(r)
        hrow = tk.Frame(right, bg=T['card'])
        hrow.pack(fill='x')
        tk.Label(hrow, text=ja_nm, bg=T['card'], fg=T['text'],
                 font=(UI_FONT, 13, 'bold')).pack(side='left')
        tk.Label(hrow, text=f'  {rk}  ', bg=T['card'], fg=col,
                 font=(UI_FONT, 10, 'bold')).pack(side='left', padx=(8, 0))

        tk.Frame(right, bg=T['line'], height=1).pack(fill='x', pady=(9, 9))

        info = [
            ('エリア', ja_region(r.get('region', ''))),
            ('出現場所', ja_term('place', r.get('place', ''))),
            ('時間帯', ja_term('time', r.get('time', ''))),
            ('季節', ja_term('season', r.get('season', ''))),
            ('天気', ja_term('weather', r.get('weather', ''))),
            ('中国語名', r.get('name', '')),
            ('ゲーム ID', r.get('id', '')),
        ]
        for lb, vl in info:
            if not vl:
                continue
            rr = tk.Frame(right, bg=T['card'])
            rr.pack(fill='x', pady=2)
            tk.Label(rr, text=lb, bg=T['card'], fg=T['muted'],
                     font=(UI_FONT, 9), width=8, anchor='w').pack(side='left')
            tk.Label(rr, text=vl, bg=T['card'], fg=T['text'],
                     font=(UI_FONT, 9), anchor='w').pack(side='left')

        sub = f"{ja_term('kind', r.get('kind',''))} · {ja_term('group', r.get('group',''))} · No.{r.get('no','')}"
        tk.Label(right, text=sub, bg=T['card'], fg=T['dim'],
                 font=(UI_FONT, 8), anchor='w').pack(fill='x', pady=(8, 0))

        # 手動マーク切替
        _found = (ja_nm in HIST.stats) or (r['name'] in HIST.stats)
        mark = tk.Label(box, text='発見済みを解除' if _found else '発見済みにする',
                        bg=T['input'], fg=T['muted'],
                        font=(UI_FONT, 8), padx=12, pady=4,
                        cursor='hand2', highlightbackground=T['border'],
                        highlightthickness=1)
        mark.pack(pady=(4, 4))

        def do_mark(e=None):
            if (ja_nm in HIST.stats) or (r['name'] in HIST.stats):
                HIST.stats.pop(ja_nm, None)
                HIST.stats.pop(r['name'], None)
            else:
                ts = time.strftime('%H:%M:%S')
                HIST.stats[ja_nm] = {'first': ts, 'last': ts, 'peak': 1,
                                     'rank': r['rank'], 'seen': 1}
            HIST.save()
            # 該当カードの枠色のみ更新（図鑑全体は再構築しない）
            _cell = state.get('codex_cell_of', {}).get(ja_nm)
            if _cell is not None:
                try:
                    _c = rcol(r['rank'], CFG.get('theme', 'dark'))
                    _cell.configure(highlightbackground=(
                        _c if (ja_nm in HIST.stats or r['name'] in HIST.stats) else T['border']))
                except Exception:
                    pass
            try:
                close()
            except Exception:
                pass

        mark.bind('<Button-1>', do_mark)
        for c in (mark,):
            c.bind('<Enter>', lambda e: c.configure(bg=T['card']), add='+')
            c.bind('<Leave>', lambda e: c.configure(bg=T['input']), add='+')

        tk.Label(box, text='余白をクリックして閉じる', bg=T['card'], fg=T['dim'],
                 font=(UI_FONT, 7)).pack(pady=(0, 12))

        w.update_idletasks()
        ww, wh = w.winfo_width(), w.winfo_height()
        x = root.winfo_rootx() + (root.winfo_width() - ww) // 2
        y = root.winfo_rooty() + (root.winfo_height() - wh) // 2
        x = max(8, min(x, w.winfo_screenwidth() - ww - 8))
        y = max(8, min(y, w.winfo_screenheight() - wh - 40))
        w.geometry(f'+{x}+{y}')

        def close(e=None):
            try:
                w.destroy()
            except Exception:
                pass
        for c in (w, box, body):
            c.bind('<Button-1>', close)
        try:
            w.focus_force()
            w.bind('<FocusOut>', lambda e: close())
        except Exception:
            pass
        w.after(20000, close)


    # ---------- 設定タブ ----------
    def build_cfg(p):
        canv = tk.Canvas(p, bg=T['bg'], highlightthickness=0)
        canv.pack(fill='both', expand=True)
        inner = tk.Frame(canv, bg=T['bg'])
        canv.create_window((0, 0), window=inner, anchor='nw')

        def on_cfg(e):
            canv.configure(scrollregion=canv.bbox('all'))
        inner.bind('<Configure>', on_cfg)

        def section(title):
            tk.Label(inner, text=title, bg=T['bg'], fg=T['accent'],
                     font=(UI_FONT, 9, 'bold')).pack(anchor='w', pady=(10, 3))

        def chk(text, key, callback=None):
            """トグル式スイッチ（オン＝●＋ハイライト背景）"""
            var = tk.BooleanVar(value=bool(CFG.get(key, False)))
            c = tk.Label(inner, bg=T['card'], fg=T['muted'],
                         font=(UI_FONT, 8), padx=9, pady=4,
                         cursor='hand2', anchor='w',
                         highlightbackground=T['border'], highlightthickness=1)

            def render():
                on = var.get()
                c.config(text=('●  ' if on else '○  ') + text,
                         bg=T['accent_bg'] if on else T['card'],
                         fg=T['accent'] if on else T['muted'])

            def cmd(e=None):
                var.set(not var.get())
                CFG[key] = var.get()
                save_cfg()
                render()
                if callback:
                    callback(var.get())

            c.bind('<Button-1>', cmd)
            c.pack(fill='x', pady=1)
            render()
            return var

        # 外観テーマ選択
        section('外観')
        row = tk.Frame(inner, bg=T['bg'])
        row.pack(anchor='w', pady=2)
        theme_btns = []

        def mk_theme(v, label):
            on = CFG.get('theme') == v
            b = tk.Label(row, text=('●  ' if on else '○  ') + label,
                         bg=T['accent_bg'] if on else T['card'],
                         fg=T['accent'] if on else T['muted'],
                         font=(UI_FONT, 8), padx=11, pady=4, cursor='hand2',
                         highlightbackground=T['border'], highlightthickness=1)
            b.pack(side='left', padx=(0, 6))

            def cmd(e=None):
                if CFG.get('theme') == v:
                    return
                CFG['theme'] = v
                save_cfg()
                rebuild()
            b.bind('<Button-1>', cmd)
            theme_btns.append(b)

        for v, l in (('dark', 'ダーク'), ('light', 'ライト'), ('clear', '透過')):
            mk_theme(v, l)

        arow = tk.Frame(inner, bg=T['bg'])
        arow.pack(fill='x', pady=(6, 2))
        tk.Label(arow, text='不透明度', bg=T['bg'], fg=T['muted'],
                 font=(UI_FONT, 8), width=8, anchor='w').pack(side='left')
        aval = tk.Label(arow, text=f"{int(CFG.get('alpha', .96) * 100)}%",
                        bg=T['bg'], fg=T['text'], font=('Consolas', 8), width=4)
        aval.pack(side='right')

        def on_alpha(v):
            CFG['alpha'] = int(v) / 100.0
            aval.config(text=f'{int(v)}%')
            apply_alpha()
            save_cfg()
        sl = tk.Scale(arow, from_=45, to=100, orient='horizontal', showvalue=False,
                      bg=T['bg'], fg=T['text'], troughcolor=T['card'],
                      highlightthickness=0, bd=0, command=on_alpha,
                      sliderrelief='flat', activebackground=T['accent'])
        sl.set(int(CFG.get('alpha', .96) * 100))
        sl.pack(side='left', fill='x', expand=True, padx=6)

        # 表示オプション
        section('表示')
        chk('インスタンスのみ（実行時オブジェクトのみ集計・高精度）', 'only_clone')
        chk('IDを表示', 'show_id')
        chk('エリアを表示', 'show_area')
        chk('図鑑収録の生物のみ表示（不明を除外）', 'only_codex')

        # ホットキー設定
        section('グローバルホットキー')
        hk_row = tk.Frame(inner, bg=T['bg'])
        hk_row.pack(fill='x', pady=(2, 2))

        hk_btn = tk.Label(hk_row, text='', bg=T['card'], fg=T['text'],
                          font=(UI_FONT, 8), padx=12, pady=4,
                          cursor='hand2', width=16,
                          highlightbackground=T['border'], highlightthickness=1)
        hk_btn.pack(side='left')

        def _refresh_hk_label():
            hk_btn.config(text=hotkey_label(CFG.get('hotkey')))

        def record_hotkey(e=None):
            win = tk.Toplevel(root)
            win.overrideredirect(True)
            try:
                win.wm_title('')
                win.wm_attributes('-toolwindow', True)
            except Exception:
                pass
            win.attributes('-topmost', True)
            win.configure(bg=T['border'])
            box = tk.Frame(win, bg=T['card'])
            box.pack(padx=1, pady=1)
            tk.Label(box, text='設定するキーを押してください', bg=T['card'], fg=T['text'],
                     font=(UI_FONT, 10, 'bold')).pack(padx=24, pady=(14, 4))
            tk.Label(box, text='任意のキー・マウスサイドボタン対応  ·  Escでキャンセル',
                     bg=T['card'], fg=T['dim'],
                     font=(UI_FONT, 7)).pack(padx=24, pady=(0, 12))
            win.update_idletasks()
            x = root.winfo_rootx() + (root.winfo_width() - win.winfo_width()) // 2
            y = root.winfo_rooty() + 200
            win.geometry('+%d+%d' % (max(0, x), max(0, y)))
            win.focus_force()

            import time as _t
            deadline = _t.time() + 8
            user32 = ctypes.windll.user32
            state_r = {'done': False}

            def finish(spec):
                if state_r['done']:
                    return
                state_r['done'] = True
                if spec is not None:
                    CFG['hotkey'] = spec
                    save_cfg()
                    _apply_hotkey()
                    _refresh_hk_label()
                try:
                    win.destroy()
                except Exception:
                    pass

            def scan():
                if state_r['done']:
                    return
                if _t.time() > deadline:
                    finish(None)
                    return
                # Esc でキャンセル
                if user32.GetAsyncKeyState(0x1B) & 0x8000:
                    finish(None)
                    return
                # マウスサイドボタン
                if user32.GetAsyncKeyState(0x05) & 0x8000:
                    finish({'type': 'mouse', 'button': 'x1'})
                    return
                if user32.GetAsyncKeyState(0x06) & 0x8000:
                    finish({'type': 'mouse', 'button': 'x2'})
                    return
                # キーボード入力
                for vk in range(0x08, 0xFF):
                    if vk in (0x1B, 0x0D):
                        continue
                    if user32.GetAsyncKeyState(vk) & 0x8000:
                        finish({'type': 'key', 'vk': vk, 'mods': 0})
                        return
                root.after(40, scan)

            root.after(120, scan)

        hk_btn.bind('<Button-1>', record_hotkey)
        _refresh_hk_label()

        chg = tk.Label(hk_row, text='変更', bg=T['card'], fg=T['muted'],
                       font=(UI_FONT, 8), padx=10, pady=4,
                       cursor='hand2',
                       highlightbackground=T['border'], highlightthickness=1)
        chg.pack(side='left', padx=(6, 0))
        chg.bind('<Button-1>', record_hotkey)

        chk('グローバルホットキーを有効化（表示／非表示）', 'hotkey_enabled')

        # ウィンドウ設定
        section('ウィンドウ')
        sz_row = tk.Frame(inner, bg=T['bg'])
        sz_row.pack(fill='x', pady=(3, 2))
        tk.Label(sz_row, text='サイズ', bg=T['bg'], fg=T['muted'],
                 font=(UI_FONT, 8), width=8, anchor='w').pack(side='left')
        U['size_btns'] = []

        def set_size(w0, h0):
            CFG['size'] = [w0, h0]
            save_cfg()
            root.geometry('%dx%d' % (w0, h0))
            root.update_idletasks()
            apply_round()
            for bb, (bw, bh) in U['size_btns']:
                on = (bw == w0 and bh == h0)
                bb.config(bg=T['accent_bg'] if on else T['card'],
                          fg=T['accent'] if on else T['muted'])

        _cur_size = CFG.get('size') or [430, 660]
        for lbl, (w0, h0) in (('小', (380, 520)), ('中', (430, 660)),
                              ('大', (520, 780)), ('特大', (620, 900))):
            bb = tk.Label(sz_row, text=lbl, bg=T['card'], fg=T['muted'],
                          font=(UI_FONT, 8), padx=10, pady=3,
                          cursor='hand2',
                          highlightbackground=T['border'], highlightthickness=1)
            bb.pack(side='left', padx=(0, 4))
            if w0 == _cur_size[0] and h0 == _cur_size[1]:
                bb.config(bg=T['accent_bg'], fg=T['accent'])
            bb.bind('<Button-1>', lambda e, a=w0, b=h0: set_size(a, b))
            U['size_btns'].append((bb, (w0, h0)))

        chk('閉じる時にトレイへ最小化', 'tray')
        chk('管理者権限で起動', 'admin')

        def reset_pos():
            CFG['pos'] = None
            save_cfg()
            nx = max(0, root.winfo_screenwidth() - W - 60)
            root.geometry(f"+{nx}+80")
        rb = tk.Label(inner, text='ウィンドウ位置をリセット', bg=T['card'], fg=T['muted'],
                      font=(UI_FONT, 8), padx=10, pady=3, cursor='hand2',
                      highlightbackground=T['border'], highlightthickness=1)
        rb.pack(anchor='w', pady=(8, 4))
        rb.bind('<Button-1>', lambda e: reset_pos())

        tk.Label(inner, text=f'データ レア度{len(RARITY)} · 日本語名{len(ID2JA)} · 中国語名{len(ID2CN)} · エリア{len(ID2AREA)}',
                 bg=T['bg'], fg=T['dim'], font=(UI_FONT, 7)).pack(anchor='w', pady=(10, 0))

    # ---------- トレイアイコン ----------
    TRAY = {'icon': None}

    def to_tray():
        if not CFG.get('tray', True):
            on_close()
            return
        start_tray()
        if TRAY.get('icon') is None:
            # トレイが使えない場合は直接非表示にし、ホットキー等で復帰
            _vis['shown'] = False
            CFG['pos'] = [root.winfo_x(), root.winfo_y()]
            save_cfg()
            root.withdraw()
            return
        _vis['shown'] = False
        root.withdraw()

    def on_close():
        CFG['pos'] = [root.winfo_x(), root.winfo_y()]
        save_cfg()
        HIST.save()
        _unregister_hotkey()
        if TRAY['icon']:
            try:
                TRAY['icon'].stop()
            except Exception:
                pass
        root.destroy()

    def tray_show(icon=None, item=None):
        try:
            root.deiconify()
            root.attributes('-topmost', True)
        except Exception:
            pass

    def tray_quit(icon=None, item=None):
        on_close()

    def start_tray():
        if TRAY['icon']:
            return
        try:
            import pystray
            from PIL import Image, ImageDraw
            img = None
            try:
                _ip = data_path('app.png')
                if os.path.exists(_ip):
                    img = Image.open(_ip).convert('RGBA').resize((64, 64), Image.LANCZOS)
            except Exception:
                img = None
            if img is None:
                img = Image.new('RGBA', (64, 64), (0, 0, 0, 0))
                d = ImageDraw.Draw(img)
                d.ellipse((6, 6, 58, 58), fill=(167, 139, 250, 255))
                d.ellipse((22, 22, 42, 42), fill=(13, 15, 20, 255))
            menu = pystray.Menu(
                pystray.MenuItem('ウィンドウを表示', tray_show, default=True),
                pystray.MenuItem('終了', tray_quit),
            )
            icon = pystray.Icon('radar', img, 'ミグアシスタント', menu)
            TRAY['icon'] = icon
            import threading
            threading.Thread(target=icon.run, daemon=True).start()
        except Exception:
            try:
                root.deiconify()
            except Exception:
                pass

    T.update(theme())
    style_ttk(T)
    build_ui()
    apply_round()
    if TRAY['icon'] is None and CFG.get('tray', True):
        start_tray()
    _start_tab = 'live'
    for _a in sys.argv:
        if _a.startswith('--tab='):
            _start_tab = _a.split('=', 1)[1]
    state = {'known': None, 'events': [], 'go_vt': None, 'last': 0, 'after': None,
             'scroll_live': 0, 'scroll_hist': 0, 'codex_scroll': 0,
             'meta': (0, 0, 0), 'prev_render': None}
    state.update({'codex_scroll': 0, 'scroll_live': 0, 'scroll_hist': 0})
    show_tab(_start_tab if _start_tab in ('live', 'hist', 'codex', 'cfg') else 'live')

    # ---------- マウスホイール ----------
    def _over(widget, xr, yr):
        """画面座標がウィジェット上にあるか判定"""
        try:
            x0, y0 = widget.winfo_rootx(), widget.winfo_rooty()
            return (x0 <= xr <= x0 + widget.winfo_width()
                    and y0 <= yr <= y0 + widget.winfo_height())
        except Exception:
            return False

    def on_wheel(e):
        d = -1 if e.delta > 0 else 1
        tab = U.get('tab')
        if tab == 'live':
            state['scroll_live'] = max(0, state.get('scroll_live', 0) + d)
            if state.get('known') is not None:
                _m = state.get('meta', (0, 0, 0))
                render_list(state['known'], sum(state['known'].values()),
                            _m[0], _m[1], _m[2], state.get('prev_render'))
        elif tab == 'hist':
            state['scroll_hist'] = max(0, state.get('scroll_hist', 0) + d)
            refresh_hist()
        # 図鑑タブはキャンバスとカード自身のバインドで処理

    root.bind_all('<MouseWheel>', on_wheel)

    # ---------- グローバルホットキー ----------
    _vis = {'shown': True}

    def toggle_window():
        try:
            _vis['shown'] = not _vis['shown']
            if not _vis['shown']:
                CFG['pos'] = [root.winfo_x(), root.winfo_y()]
                save_cfg()
                root.withdraw()
            else:
                if CFG.get('pos'):
                    root.geometry('+%d+%d' % tuple(CFG['pos']))
                root.deiconify()
                root.attributes('-topmost', True)
                root.lift()
        except Exception:
            pass

    def _hk_cb():
        # サブスレッドからメインスレッドへ UI 操作を委譲
        try:
            root.after(0, toggle_window)
        except Exception:
            pass

    def _apply_hotkey():
        if CFG.get('hotkey_enabled') and CFG.get('hotkey'):
            return register_hotkey(CFG['hotkey'], _hk_cb)
        _unregister_hotkey()
        return False

    _apply_hotkey()

    PREVIEW = [
        ('Cre_4insect_muxingshufu(Clone)', 1),
        ('Cre_4insect_xiaochoushufu(Clone)', 1),
        ('Cre_2biobeach_zhengzhiaijiexie(Clone)', 2),
        ('Cre_2biobeach_changmaolongxia(Clone)', 1),
        ('Cre_3fish_yueliangyu(Clone)', 1),
        ('Cre_3fish_jinxiulongxia(Clone)', 2),
        ('Cre_3fish_taiyangyu(Clone)', 4),
        ('Cre_4insect_huangqing(Clone)', 6),
        ('Cre_3fish_caoyu(Clone)', 12),
        ('Cre_3fish_smallshadow(Clone)', 23),
        ('Cre_2biobeach_xia(Clone)', 9),
    ]

    def scan_current():
        """(cur, total, clones, protos, parts) を返す"""
        oc = bool(CFG.get('only_clone', True))
        if preview:
            cur = collections.Counter()
            for nm_, n in PREVIEW:
                p = parse_cre(nm_)
                if p:
                    cur[(p[0], p[1])] += n
            t = sum(cur.values())
            return cur, t, t, 0, 0

        go_list = state['all'].get(state['go_vt'], [])
        cur = collections.Counter()
        total = parts = clones = protos = 0
        names = batch_names(h, go_list) if go_list else {}
        for a in go_list:
            s = names.get(a)
            if not s or not (s.startswith('Cre_') or '_Cre_' in s):
                continue
            if s.startswith(('Audio_', 'Eff_')):
                continue
            is_clone = '(Clone)' in s
            if is_clone:
                clones += 1
            else:
                protos += 1
            if oc and not is_clone:
                continue
            if re.search(r'_(lod\d?|lodroot|body|normalwing|effwing|wing|shadowfin'
                         r'|chibang|dimian|mat|idle|holdshrimp\w*|codex\w*|gallery\w*'
                         r'|simplified|emission|normal|diffuse|mask'
                         r'|struggle|move\w*|reach\w*|stand\w*|attack\w*|swim\w*'
                         r'|wanxiangguan|climb\w*|fly\w*|eat\w*|sleep\w*'
                         r'|hide\w*|fleec\w*|get\w*|show\w*|loop\w*|reach\w*'
                         r'|[bdnse]|[owmcs]_?[dms]?)\b', s, re.I):
                parts += 1
                continue
            head = read_mem(h, a, ACTIVE_OFF + 1)
            if not head or len(head) < ACTIVE_OFF + 1:
                continue
            if head[ACTIVE_OFF] != 1:
                continue
            p = parse_cre(s)
            if p:
                cur[(p[0], p[1])] += 1
                total += 1
        return cur, total, clones, protos, parts

    def show_detail(idx):
        """リスト行クリックで詳細ポップアップを表示"""
        shown = state.get('shown') or []
        if idx >= len(shown):
            return
        _pw = state.get('live_win')
        if _pw is not None:
            try:
                _pw.destroy()
            except Exception:
                pass
            state['live_win'] = None
        nm, cnt, rar = shown[idx]
        key = (state.get('merged_key') or {}).get(nm, '')
        cn = cn_name_of(key)
        st = HIST.stats.get(nm) or HIST.stats.get(cn, {})
        area = ja_region(ID2AREA.get(key, ''))
        col = rcol(rar, CFG.get('theme', 'dark'))

        w = tk.Toplevel(root)
        w.overrideredirect(True)
        try:
            w.wm_title('')
            w.wm_attributes('-toolwindow', True)
        except Exception:
            pass
        w.attributes('-topmost', True)
        w.configure(bg=T['border'])

        box = tk.Frame(w, bg=T['card'])
        box.pack(padx=1, pady=1)

        head = tk.Frame(box, bg=T['card'])
        head.pack(fill='x', padx=12, pady=(10, 4))
        tk.Label(head, text='●', bg=T['card'], fg=col,
                 font=(UI_FONT, 10)).pack(side='left')
        tk.Label(head, text=nm, bg=T['card'], fg=T['text'],
                 font=(UI_FONT, 11, 'bold')).pack(side='left', padx=(6, 0))
        tk.Label(head, text=f'  {rar}  ', bg=T['card'], fg=col,
                 font=(UI_FONT, 8, 'bold')).pack(side='right')

        tk.Frame(box, bg=T['line'], height=1).pack(fill='x', padx=12, pady=(0, 6))

        rows_info = [
            ('現在の数量', f'{cnt} 匹'),
            ('出現エリア', area or '不明'),
            ('中国語名', cn or '—'),
            ('ゲーム ID', key or '—'),
            ('初回発見', st.get('first', '—')),
            ('最終出現', st.get('last', '—')),
            ('累計回数', str(st.get('seen', 0))),
            ('最大同時出現', f"{st.get('peak', 0)} 匹"),
        ]
        for label, val in rows_info:
            r0 = tk.Frame(box, bg=T['card'])
            r0.pack(fill='x', padx=12, pady=1)
            tk.Label(r0, text=label, bg=T['card'], fg=T['muted'],
                     font=(UI_FONT, 8), width=11, anchor='w').pack(side='left')
            tk.Label(r0, text=val, bg=T['card'], fg=T['text'],
                     font=(UI_FONT, 8), anchor='w').pack(side='left')

        tip = tk.Label(box, text='クリックで閉じる', bg=T['card'], fg=T['dim'],
                       font=(UI_FONT, 7))
        tip.pack(pady=(6, 8))

        w.update_idletasks()
        ww, wh = w.winfo_width(), w.winfo_height()
        # リスト右側に配置し、画面外に出る場合は左側へ
        x = root.winfo_rootx() + root.winfo_width() + 8
        y = root.winfo_rooty() + 150 + idx * 25
        if x + ww > w.winfo_screenwidth():
            x = root.winfo_rootx() - ww - 8
        if x < 0:
            x = 8
        if y + wh > w.winfo_screenheight():
            y = w.winfo_screenheight() - wh - 40
        w.geometry(f'+{x}+{y}')

        def close(e=None):
            try:
                w.destroy()
            except Exception:
                pass
        state['live_win'] = w
        for c in (w, box, head):
            c.bind('<Button-1>', close)
        try:
            w.focus_force()
            w.bind('<FocusOut>', lambda e: close())
        except Exception:
            pass
        w.after(12000, close)

    def render_list(cur, total, clones, protos, parts, prev):
        if 'v_live' not in U:
            return
        rank = {'虹': 0, '金': 1, '紫': 2, '緑': 3, '白': 4, '?': 5}
        # 表示名ごとに集計（同名時は合算し、最高レア度を採用）
        merged = {}
        merged_key = {}
        for (g, k), cnt in cur.items():
            nm = display_name(g, k, k)
            rar = rarity_of(k)
            if nm in merged:
                merged[nm][0] += cnt
                if rank.get(rar, 9) < rank.get(merged[nm][1], 9):
                    merged[nm][1] = rar
                    merged_key[nm] = k
            else:
                merged[nm] = [cnt, rar]
                merged_key[nm] = k
        # 検索・レア度・エリア絞り込み（日本語・ひらがな/カタカナ・中国語・ゲームID対応）
        q = U['search'].get().strip().lower()
        nq = norm_ja(q)
        fr = U['filter']['rank']
        reg = ja_region(CFG.get('region', 'すべて')) or 'すべて'
        shown = []
        for nm, (cnt, rar) in merged.items():
            if fr != 'すべて' and rar != fr:
                continue
            k_ = merged_key.get(nm, '')
            if q:
                cn_ = cn_name_of(k_)
                a_cn = ID2AREA.get(k_, '')
                a_ja = ja_region(a_cn) if a_cn else ''
                if not (nq in norm_ja(nm)
                        or q in cn_.lower()
                        or q in k_.lower()
                        or (a_ja and nq in norm_ja(a_ja))
                        or (a_cn and q in a_cn.lower())):
                    continue
            if reg != 'すべて':
                a = ja_region(ID2AREA.get(k_, ''))
                if not (reg in a or '全エリア' in a or not a):
                    continue
            if CFG.get('only_codex') and k_ not in ID2CN:
                continue
            shown.append((nm, cnt, rar))
        _mode = state.get('sort_mode', 0)
        if _mode == 1:      # 数量順
            shown.sort(key=lambda x: -x[1])
        elif _mode == 2:    # 名前順
            shown.sort(key=lambda x: x[0])
        else:               # レア度順
            shown.sort(key=lambda x: (rank.get(x[2], 9), -x[1]))
        state['shown'] = shown
        state['merged_key'] = merged_key
        U['v_live'].config(text=str(total))
        U['v_kind'].config(text=str(len(cur)))
        U['v_show'].config(text=str(len(shown)))

        # スクロールウィンドウ（表示高さに応じて 1 ページの行数を算出）
        per = len(U['ROWS'])
        try:
            _bh = U['live_body'].winfo_height()
            if _bh > 40:
                per = max(6, _bh // 26)
                per = min(per, len(U['ROWS']))
        except Exception:
            pass
        state['live_per'] = per
        off = min(state.get('scroll_live', 0), max(0, len(shown) - per))
        state['scroll_live'] = max(0, off)
        view = shown[off:off + per]
        pos = (f'   {off + 1}-{off + len(view)}/{len(shown)}'
               if len(shown) > per else '')
        U['stat'].config(text=f'インスタンス {clones}   プレハブ {protos}   パーツ {parts}'
                              f'{pos}   {time.strftime("%H:%M:%S")}')

        # 事前生成した行を差分更新（ウィジェット再生成によるちらつきを防止）
        for i, (r, bar, rar_l, nm_l, num_l) in enumerate(U['ROWS']):
            if i < min(per, len(view)):
                nm, cnt, rar = view[i]
                delta = ''
                if prev is not None:
                    pv = 0
                    for (g0, k0), c0 in prev.items():
                        if display_name(g0, k0, k0) == nm:
                            pv += c0
                    d = cnt - pv
                    if d > 0:
                        delta = f' +{d}'
                    elif d < 0:
                        delta = f' {d}'
                col = rcol(rar, CFG.get('theme', 'dark'))
                bar.config(bg=col)
                rar_l.config(text=rar, fg=col)
                key = merged_key.get(nm, '')
                extra = ''
                if CFG.get('show_id'):
                    extra += f'  [{key}]'
                if CFG.get('show_area'):
                    a = ja_region(ID2AREA.get(key, ''))
                    if a:
                        extra += f'  ·{a}'
                nm_l.config(text=f'{nm}{extra}', fg=col)
                num_l.config(
                    text=f'×{cnt}{delta}',
                    fg=T['ok'] if delta.startswith(' +') else
                       (T['bad'] if delta.strip().startswith('-') else T['muted']))
                r.pack(fill='x')
            else:
                r.pack_forget()

    def full_scan():
        found = scan_objects(h, vt)
        gv = None
        for v, addrs in sorted(found.items(), key=lambda kv: -len(kv[1]))[:10]:
            ok = sum(1 for a in addrs[:40] if get_name(h, a))
            if ok >= 32 and len(addrs) > 3000:
                gv = v
                break
        state['go_vt'] = gv
        state['all'] = found
        return found.get(gv, [])

    def tick():
        try:
            if not preview and state['go_vt'] is None:
                full_scan()
                root.after(3000, tick)
                return

            cur, total, clones, protos, parts = scan_current()

            prev = state['known']
            if prev is None:
                # 初回スキャン：現在出現中の生物を「発見」として記録
                now = time.strftime('%H:%M:%S')
                for key, n in cur.items():
                    g, k = key
                    nm = display_name(g, k, k)
                    rk = rarity_of(k)
                    state['events'].insert(0, (now, '＋', nm, rk, n))
                    if not preview:
                        HIST.push(nm, rk, '＋', n)
            else:
                now = time.strftime('%H:%M:%S')
                for key in cur:
                    if cur[key] > prev.get(key, 0):
                        g, k = key
                        nm = display_name(g, k, k)
                        rk = rarity_of(k)
                        state['events'].insert(0, (now, '＋', nm, rk, cur[key]))
                        if not preview:
                            HIST.push(nm, rk, '＋', cur[key])
                for key in prev:
                    if cur.get(key, 0) < prev[key]:
                        g, k = key
                        nm = display_name(g, k, k)
                        rk = rarity_of(k)
                        state['events'].insert(0, (now, '－', nm, rk, cur.get(key, 0)))
                        if not preview:
                            HIST.push(nm, rk, '－', cur.get(key, 0))
            state['events'] = state['events'][:22]

            state['known'] = cur
            if HIST.dirty:
                HIST.save()

            state['meta'] = (clones, protos, parts)
            state['prev_render'] = prev
            render_list(cur, total, clones, protos, parts, prev)

            state['after'] = root.after(700, tick)
        except Exception as e:
            try:
                U['stat'].config(text=f'エラー: {e}')
            except Exception:
                pass
            state['after'] = root.after(2000, tick)

    tick()

    if '--selftest' in sys.argv:
        def _dump():
            print('--- UI セルフテスト ---')
            print('ウィンドウ:', root.winfo_width(), 'x', root.winfo_height())
            print('統計:', U['v_live'].cget('text'), '/', U['v_kind'].cget('text'),
                  '/', U['v_show'].cget('text'))
            print('ステータス:', U['stat'].cget('text'))
            rows = []
            for i, (r, bar, rar_l, nm_l, num_l) in enumerate(U['ROWS']):
                if nm_l.cget('text'):
                    rows.append(f"  {rar_l.cget('text'):<2} {nm_l.cget('text'):<24} {num_l.cget('text')}")
            print('リスト:')
            print('\n'.join(rows[:8]) if rows else '  (空)')

            # タブ切替テスト
            for tb in ('hist', 'codex', 'cfg', 'live'):
                show_tab(tb)
                root.update()
            print('タブ切替 OK')

            # 図鑑タブ検証
            show_tab('codex')
            root.update()
            grp = U['codex_group'].get() if 'codex_group' in U else '?'
            n_cells = len(state.get('codex_view') or [])
            print(f'図鑑タブ: グループ={grp}  件数={n_cells}  位置={U["codex_pos"].cget("text") if "codex_pos" in U else "-"}')
            _fl = U.get('codex_filters') or {}
            print(f'  フィルター: {list(_fl)}')
            for _k, _v in (('region', 'ヘシャ'), ('season', '冬'), ('time', '夜'), ('weather', '雨')):
                if _k in _fl:
                    _fl[_k].set(_v)
                    refresh_codex()
                    print(f'  {_k}={_v} -> {len(state.get("codex_view") or [])} 件')
                    _fl[_k].set('すべて')
            U['codex_group'].set('すべて')
            refresh_codex()
            print(f'  グループ=すべて -> {len(state.get("codex_view") or [])} 件')
            for _q in ('ロブスター', 'ろぶすたー', '螯龙虾', 'aolongxia'):
                U['codex_search'].set(_q)
                refresh_codex()
                print(f'  検索 "{_q}" -> {len(state.get("codex_view") or [])} 件')
            U['codex_search'].set('')
            U['codex_group'].set(grp)
            refresh_codex()
            show_tab('live')
            root.update()

            # テーマ切替テスト
            for th in ('light', 'clear', 'dark'):
                CFG['theme'] = th
                rebuild()
                root.update()
                filled = sum(1 for (r, b, rl, nl, num) in U['ROWS'] if nl.cget('text'))
                cur_tab = U.get('tab')
                print(f'テーマ {th} OK  タブ={cur_tab}  行数={filled}')
            print('履歴件数:', len(HIST.events))
            sys.stdout.flush()
            if TRAY['icon']:
                try:
                    TRAY['icon'].stop()
                except Exception:
                    pass
            try:
                root.destroy()
            except Exception:
                pass
            os._exit(0)
        root.after(2500, _dump)

    root.mainloop()
    if h:
        k32.CloseHandle(h)
    return 0


if __name__ == '__main__':
    sys.exit(main())
