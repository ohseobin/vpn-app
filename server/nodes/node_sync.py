#!/usr/bin/env python3
"""추가 서버: 도쿄에서 사용자 목록을 받아 Xray와 AmneziaWG에 반영한다."""
import base64, hashlib, hmac, json, os, subprocess, time, urllib.request

CONF = "/usr/local/etc/xray/config.json"
API, TOKEN = os.environ["API"], os.environ["NODE_TOKEN"]

def ss_key(psk, uuid):
    return base64.b64encode(hmac.new(base64.b64decode(psk), uuid.encode(), hashlib.sha256).digest()[:16]).decode()

XRAY = "/usr/local/bin/xray"
wg_last = {}

GEOSITE = os.environ.get("GEOSITE", "/usr/local/share/xray/geosite.dat")

def add_adblock(cfg):
    """광고 도메인을 서버에서 막는다. geosite.dat이 없으면 건드리지 않는다."""
    if not os.path.exists(GEOSITE): return
    for ib in cfg["inbounds"]:  # 도메인을 알아야 막을 수 있다. routeOnly: 목적지는 바꾸지 않는다
        if ib.get("tag") != "api": ib["sniffing"] = {"enabled": True, "destOverride": ["http", "tls", "quic"], "routeOnly": True}
    out = cfg.setdefault("outbounds", [])
    if not out: out.append({"protocol": "freedom"})  # 첫 번째가 기본 출구
    if not any(o.get("tag") == "adblock" for o in out): out.append({"tag": "adblock", "protocol": "blackhole"})
    rules = cfg.setdefault("routing", {}).setdefault("rules", [])
    if not any(r.get("outboundTag") == "adblock" for r in rules):
        rules.append({"type": "field", "domain": ["geosite:category-ads-all"], "outboundTag": "adblock"})

def add_stats(cfg):
    """Xray에 사용량 집계를 켠다. 바뀌었으면 True."""
    before = json.dumps(cfg, sort_keys=True)
    cfg["stats"] = {}
    cfg["api"] = {"tag": "api", "services": ["StatsService"]}
    level = cfg.setdefault("policy", {}).setdefault("levels", {}).setdefault("0", {})
    level.update(statsUserUplink=True, statsUserDownlink=True, statsUserOnline=True)
    if not any(i.get("tag") == "api" for i in cfg["inbounds"]):
        cfg["inbounds"].append({"tag": "api", "listen": "127.0.0.1", "port": 10085, "protocol": "dokodemo-door", "settings": {"address": "127.0.0.1"}})
    rules = cfg.setdefault("routing", {}).setdefault("rules", [])
    if not any(r.get("outboundTag") == "api" for r in rules):
        rules.insert(0, {"type": "field", "inboundTag": ["api"], "outboundTag": "api"})
    add_adblock(cfg)
    return json.dumps(cfg, sort_keys=True) != before

def xray_api(*a):
    r = subprocess.run([XRAY, "api", a[0], "--server=127.0.0.1:10085", *a[1:]], check=True, capture_output=True, text=True, timeout=10)
    return json.loads(r.stdout or "{}")

def add_endpoints(active, names, ips):
    """AmneziaWG·WireGuard로 방금 통신한 계정의 접속 주소. 나라 확인에만 쓴다("u:")."""
    for cmd, iface in {(c, i) for c, i, _ in active}:
        try: out = subprocess.run([cmd, "show", iface, "endpoints"], check=True, capture_output=True, text=True, timeout=10).stdout
        except Exception: continue
        for line in out.splitlines():
            key, _, end = line.partition("\t")
            if (cmd, iface, key) in active and end != "(none)":
                ips.setdefault("u:" + names[key], []).append(end.rsplit(":", 1)[0])

def collect(users, usage, ips):
    """usage에는 바이트를 더하고(보낼 때까지 보관), ips에는 지금 접속 주소를 담는다."""
    try:
        for st in xray_api("statsquery", "-pattern", "user>>>", "-reset").get("stat", []):
            name = st["name"].split(">>>")[1][2:]
            usage[name] = usage.get(name, 0) + int(st.get("value", 0))
        for item in xray_api("statsgetallonlineusers").get("users", []):
            email = item.split(">>>")[1]
            if email[:2] in ("u:", "s:"):  # 앱 접속("u:")은 중국 접속 확인에만 쓴다
                ips[email[2:] if email[0] == "s" else email] = list(xray_api("statsonlineiplist", "-email", email).get("ips", {}))
    except Exception:
        pass
    names = {u["awgKey"]: u["name"] for u in users if "awgKey" in u}
    active = set()
    for cmd, iface in (("awg", "awg0"), ("wg", "wg0")):
        try:
            out = subprocess.run([cmd, "show", iface, "transfer"], check=True, capture_output=True, text=True, timeout=10).stdout
        except Exception:
            continue
        for line in out.splitlines():
            key, rx, tx = line.split("\t")
            total, last = int(rx) + int(tx), wg_last.get((iface, key))
            wg_last[(iface, key)] = total
            if last is not None and key in names:
                usage[names[key]] = usage.get(names[key], 0) + (total - last if total >= last else total)
                if total != last: active.add((cmd, iface, key))
    add_endpoints(active, names, ips)

def apply_xray(users, subs=(), before_restart=lambda: None):
    cfg = json.load(open(CONF))
    changed = False
    for ib in cfg["inbounds"]:
        if ib.get("tag") == "api": continue
        st = ib["settings"]
        new = [c for c in st["clients"] if c.get("email") == "reserved"]
        for u in users:
            if ib["protocol"] == "hysteria": c = {"auth": u["uuid"]}
            elif ib["protocol"] == "shadowsocks": c = {"password": ss_key(st["password"], u["uuid"])}
            elif ib["tag"] == "xhttp": c = {"id": u["uuid"]}
            else: c = {"id": u["uuid"], "flow": "xtls-rprx-vision"}
            new.append({**c, "email": "u:" + u["name"]})
        if ib["protocol"] == "hysteria":
            new += [{"auth": s["uuid"], "email": "s:" + s["name"]} for s in subs]
        if ib["protocol"] == "vless":
            flow = {} if ib["tag"] == "xhttp" else {"flow": "xtls-rprx-vision"}
            new += [{"id": s["uuid"], **flow, "email": "s:" + s["name"]} for s in subs]
        changed = changed or new != st["clients"]
        st["clients"] = new
    plain = json.dumps(cfg)
    changed = add_stats(cfg) or changed
    if changed:
        before_restart()
        tmp = CONF + ".new.json"
        with open(tmp, "w") as f: json.dump(cfg, f, indent=2)
        if subprocess.run([XRAY, "run", "-test", "-c", tmp], capture_output=True).returncode:  # 못 읽으면 추가 설정만 뺀다
            with open(tmp, "w") as f: f.write(plain)
        os.chmod(tmp, 0o644)
        os.replace(tmp, CONF)
        subprocess.run(["systemctl", "restart", "xray"], check=True)

def apply_peers(users, cmd, iface, ip_key):
    want = {u["awgKey"]: u[ip_key] + "/32" for u in users if "awgKey" in u and ip_key in u}
    out = subprocess.run([cmd, "show", iface, "allowed-ips"], check=True, capture_output=True, text=True).stdout
    have = dict(l.split("\t", 1) for l in out.splitlines() if "\t" in l)
    for key in have:
        if key not in want: subprocess.run([cmd, "set", iface, "peer", key, "remove"], check=True)
    for key, ip in want.items():
        if have.get(key) != ip: subprocess.run([cmd, "set", iface, "peer", key, "allowed-ips", ip], check=True)

usage, users = {}, []
while True:
    ips = {}
    try:
        collect(users, usage, ips)
        if usage or ips:
            body = json.dumps({"usage": usage, "ips": ips}).encode()
            urllib.request.urlopen(urllib.request.Request(API + "/api/node/usage", body,
                {"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"}), timeout=15)
            usage = {}
    except Exception as e:
        print("usage failed:", e, flush=True)
    try:
        req = urllib.request.Request(API + "/api/node", headers={"Authorization": "Bearer " + TOKEN})
        data = json.load(urllib.request.urlopen(req, timeout=15))
        users = data["users"]
        apply_xray(users, data.get("subs", []), lambda: collect(users, usage, {}))
        apply_peers(users, "awg", "awg0", "awgIp")
        if os.path.exists("/etc/wireguard/wg0.pub"): apply_peers(users, "wg", "wg0", "wgIp")
    except Exception as e:
        print("sync failed:", e, flush=True)
    time.sleep(20)
