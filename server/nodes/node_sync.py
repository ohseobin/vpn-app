#!/usr/bin/env python3
"""추가 서버: 도쿄에서 사용자 목록을 받아 Xray와 AmneziaWG에 반영한다."""
import base64, hashlib, hmac, json, os, subprocess, time, urllib.request

CONF = "/usr/local/etc/xray/config.json"
API, TOKEN = os.environ["API"], os.environ["NODE_TOKEN"]

def ss_key(psk, uuid):
    return base64.b64encode(hmac.new(base64.b64decode(psk), uuid.encode(), hashlib.sha256).digest()[:16]).decode()

def apply_xray(users):
    cfg = json.load(open(CONF))
    changed = False
    for ib in cfg["inbounds"]:
        st = ib["settings"]
        new = [c for c in st["clients"] if c.get("email") == "reserved"]
        for u in users:
            if ib["protocol"] == "hysteria": c = {"auth": u["uuid"]}
            elif ib["protocol"] == "shadowsocks": c = {"password": ss_key(st["password"], u["uuid"])}
            elif ib["tag"] == "xhttp": c = {"id": u["uuid"]}
            else: c = {"id": u["uuid"], "flow": "xtls-rprx-vision"}
            new.append({**c, "email": "u:" + u["name"]})
        changed = changed or new != st["clients"]
        st["clients"] = new
    if changed:
        with open(CONF, "w") as f: json.dump(cfg, f, indent=2)
        subprocess.run(["systemctl", "restart", "xray"], check=True)

def apply_peers(users, cmd, iface, ip_key):
    want = {u["awgKey"]: u[ip_key] + "/32" for u in users if "awgKey" in u and ip_key in u}
    out = subprocess.run([cmd, "show", iface, "allowed-ips"], check=True, capture_output=True, text=True).stdout
    have = dict(l.split("\t", 1) for l in out.splitlines() if "\t" in l)
    for key in have:
        if key not in want: subprocess.run([cmd, "set", iface, "peer", key, "remove"], check=True)
    for key, ip in want.items():
        if have.get(key) != ip: subprocess.run([cmd, "set", iface, "peer", key, "allowed-ips", ip], check=True)

while True:
    try:
        req = urllib.request.Request(API + "/api/node", headers={"Authorization": "Bearer " + TOKEN})
        users = json.load(urllib.request.urlopen(req, timeout=15))["users"]
        apply_xray(users)
        apply_peers(users, "awg", "awg0", "awgIp")
        if os.path.exists("/etc/wireguard/wg0.pub"): apply_peers(users, "wg", "wg0", "wgIp")
    except Exception as e:
        print("sync failed:", e, flush=True)
    time.sleep(20)
