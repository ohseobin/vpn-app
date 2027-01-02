"""접속 주소가 중국인지 본다. 주소는 저장하지 않고, 최근 1시간에 몇 계정이었는지만 메모리에 둔다."""
import bisect, ipaddress, os, time

GEOIP = os.environ.get("GEOIP", "/usr/local/share/xray/geoip.dat")
KEEP = 3600
seen = {}  # 계정 -> 마지막으로 중국에서 접속한 시각
_ranges = None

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

def ranges():
    """Xray의 geoip.dat에서 중국 대역만 읽는다. {4: (시작들, 끝들), 6: ...}"""
    global _ranges
    if _ranges is None:
        found = {4: [], 6: []}
        try:
            with open(GEOIP, "rb") as f: data = memoryview(f.read())
            for _, entry in _fields(data):
                parts = list(_fields(entry))
                if not any(n == 1 and bytes(v) == b"CN" for n, v in parts): continue
                for n, cidr in parts:
                    if n != 2: continue
                    c = dict(_fields(cidr))
                    net = ipaddress.ip_network((bytes(c[1]), c.get(2, 0)), strict=False)
                    found[net.version].append((int(net.network_address), int(net.broadcast_address)))
        except OSError:
            pass
        _ranges = {v: tuple(map(list, zip(*sorted(r)))) or ([], []) for v, r in found.items()}
    return _ranges

def is_china(ip):
    try: a = ipaddress.ip_address(ip.strip("[]"))
    except ValueError: return False
    if a.version == 6 and a.ipv4_mapped: a = a.ipv4_mapped
    starts, ends = ranges()[a.version]
    i = bisect.bisect_right(starts, int(a)) - 1
    return i >= 0 and int(a) <= ends[i]

def note(name, ips):
    if any(is_china(ip) for ip in ips): seen[name] = time.time()

def count():
    now = time.time()
    for k in [k for k, t in seen.items() if now - t > KEEP]: seen.pop(k, None)
    return len(seen)
