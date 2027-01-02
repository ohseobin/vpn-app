"""접속 주소의 나라를 센다. IP는 저장하지 않고, 최근 1시간의 (계정, 나라)만 메모리에 둔다."""
import array, bisect, ipaddress, os, threading, time

GEOIP = os.environ.get("GEOIP", "/opt/vpn/country.dat")  # v2fly/geoip (setup-nodes.sh가 받는다)
KEEP = 3600
seen = {}  # 계정 -> (나라 코드, 시각)
NAMES = {"CN": "중국", "KR": "한국", "JP": "일본", "US": "미국", "SG": "싱가포르", "HK": "홍콩", "TW": "대만", "IE": "아일랜드",
         "RU": "러시아", "IR": "이란", "VN": "베트남", "TH": "태국", "GB": "영국", "DE": "독일", "CA": "캐나다", "AU": "호주"}
_table = None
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

def _load():
    """(시작, 끝, 나라번호, 나라 목록). 서버 주소가 IPv4라서 접속자도 IPv4뿐이다."""
    codes, rows = [], array.array("Q")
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
            if len(c[1]) != 4: continue
            prefix = c.get(2, 0)
            start = int.from_bytes(c[1], "big") >> (32 - prefix) << (32 - prefix)
            rows.append(start << 32 | prefix << 16 | len(codes) - 1)  # 한 줄을 8바이트로
    ordered = sorted(rows)
    return (array.array("I", (r >> 32 for r in ordered)), array.array("I", ((r >> 32) + (1 << (32 - (r >> 16 & 0xFF))) - 1 for r in ordered)),
            array.array("H", (r & 0xFFFF for r in ordered)), codes)

def lookup(ip):
    """나라 코드. 모르면 빈 문자열."""
    global _table
    with _lock:
        if _table is None:
            try: _table = _load()
            except OSError: return ""  # 파일이 아직 없으면 다음에 다시
    try: a = ipaddress.ip_address(ip.strip("[]"))
    except ValueError: return ""
    if a.version == 6 and a.ipv4_mapped: a = a.ipv4_mapped
    if not a.is_global: return ""
    if a.version != 4: return ""
    starts, ends, who, codes = _table
    n = int(a)
    i = bisect.bisect_right(starts, n) - 1
    return codes[who[i]] if i >= 0 and n <= ends[i] else ""

def note(name, ips):
    for ip in ips:
        code = lookup(ip)
        if code: seen[name] = (code, time.time())

def summary():
    """[(나라 이름, 계정 수)] 많은 순."""
    now = time.time()
    for k in [k for k, (_, t) in list(seen.items()) if now - t > KEEP]: seen.pop(k, None)
    total = {}
    for code, _ in list(seen.values()): total[NAMES.get(code, code)] = total.get(NAMES.get(code, code), 0) + 1
    return sorted(total.items(), key=lambda x: -x[1])
