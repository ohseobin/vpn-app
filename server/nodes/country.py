"""접속 주소의 나라를 센다. IP는 저장하지 않고, 최근 1시간의 (계정, 나라)만 메모리에 둔다."""
import array, bisect, hashlib, ipaddress, os, threading, time

GEOIP = os.environ.get("GEOIP", "/opt/vpn/country.dat")  # v2fly/geoip (setup-nodes.sh가 받는다)
KEEP = 3600
seen = {}  # 계정 -> (나라 코드, 시각)
visits = {}  # 방문자 표시(주소를 되돌릴 수 없게 바꾼 값) -> (나라 코드, 시각)
unknown = 0.0  # 중계 서버가 방문자 주소를 안 넘긴 마지막 시각
_salt = os.urandom(16)
NAMES = {"CN": "중국", "KR": "한국", "JP": "일본", "US": "미국", "SG": "싱가포르", "HK": "홍콩", "TW": "대만", "IE": "아일랜드",
         "RU": "러시아", "IR": "이란", "VN": "베트남", "TH": "태국", "GB": "영국", "DE": "독일", "CA": "캐나다", "AU": "호주"}
_tables = {}
_lock = threading.Lock()

def _fields(buf):
    """protobuf의 (번호, 값)들."""
    i = 0
    def varint():
        nonlocal i
        n = shift = 0
        while True:
            b = buf[i]; i += 1
            n |= (b & 0x7F) << shift; shift += 7
            if b < 128: return n
    while i < len(buf):
        key = varint()
        if key & 7 == 2:
            size = varint(); yield key >> 3, buf[i:i + size]; i += size
        elif key & 7 == 0: yield key >> 3, varint()
        else: return

def _load(version):
    """(시작, 끝, 나라번호, 나라 목록). IPv6는 앞 64비트만 본다. 필요한 쪽만 읽는다."""
    size, bits, kind = (4, 32, "I") if version == 4 else (16, 64, "Q")
    codes, rows = [], []
    with open(GEOIP, "rb") as f: data = memoryview(f.read())
    for _, entry in _fields(data):
        code, cidrs = "", []
        for n, v in _fields(entry):
            if n == 1: code = bytes(v).decode()
            elif n == 2: cidrs.append(v)
        if len(code) != 2: continue  # PRIVATE, CLOUDFLARE 같은 묶음은 나라가 아니다
        codes.append(code)
        for cidr in cidrs:
            c = dict(_fields(cidr))
            if len(c[1]) != size: continue
            prefix = min(c.get(2, 0), bits)
            start = int.from_bytes(c[1][:bits // 8], "big") >> (bits - prefix) << (bits - prefix)
            rows.append(start << 24 | prefix << 16 | len(codes) - 1)
    rows.sort()
    return (array.array(kind, (r >> 24 for r in rows)), array.array(kind, ((r >> 24) + (1 << (bits - (r >> 16 & 0xFF))) - 1 for r in rows)),
            array.array("H", (r & 0xFFFF for r in rows)), codes)

def lookup(ip):
    """나라 코드. 모르면 빈 문자열."""
    try: a = ipaddress.ip_address(ip.strip("[]"))
    except ValueError: return ""
    if a.version == 6 and a.ipv4_mapped: a = a.ipv4_mapped
    if not a.is_global: return ""
    with _lock:
        if a.version not in _tables:
            try: _tables[a.version] = _load(a.version)
            except OSError: return ""  # 파일이 아직 없으면 다음에 다시
    starts, ends, who, codes = _tables[a.version]
    n = int(a) if a.version == 4 else int(a) >> 64
    i = bisect.bisect_right(starts, n) - 1
    return codes[who[i]] if i >= 0 and n <= ends[i] else ""

def visit(ip):
    """사이트 방문 한 번. 같은 주소는 한 명으로 센다."""
    code = lookup(ip)
    if code and len(visits) < 10000: visits[hashlib.sha256(_salt + ip.encode()).digest()[:12]] = (code, time.time())

def note(name, ips):
    for ip in ips:
        code = lookup(ip)
        if code: seen[name] = (code, time.time())

def summary(table=None):
    """[(나라 이름, 수)] 많은 순. table을 안 주면 VPN에 접속한 계정."""
    table = seen if table is None else table
    now = time.time()
    for k in [k for k, (_, t) in list(table.items()) if now - t > KEEP]: table.pop(k, None)
    total = {}
    for code, _ in list(table.values()): total[NAMES.get(code, code)] = total.get(NAMES.get(code, code), 0) + 1
    return sorted(total.items(), key=lambda x: -x[1])
