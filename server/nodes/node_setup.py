#!/usr/bin/env python3
"""추가 서버의 Xray 설정을 만들고, 도쿄에 등록할 정보를 /tmp/node.json 에 쓴다."""
import base64, hashlib, json, os, secrets, subprocess, sys

NODE_ID, NAME, ADDRESS, TOKEN = sys.argv[1:5]
CONF = "/usr/local/etc/xray/config.json"
INFO = "/etc/vpn-node.json"
SNI = "www.lovelive-anime.jp"

def run(*a):
    return subprocess.run(a, check=True, capture_output=True, text=True).stdout

if not os.path.exists(INFO):
    lines = run("/usr/local/bin/xray", "x25519").splitlines()
    priv, pub = lines[0].split()[-1], lines[1].split()[-1]
    short, path, psk = secrets.token_hex(8), "/" + secrets.token_hex(6), base64.b64encode(secrets.token_bytes(16)).decode()
    key = lambda: base64.b64encode(secrets.token_bytes(16)).decode()
    reality = {"dest": SNI + ":443", "serverNames": [SNI], "privateKey": priv, "shortIds": [short]}
    cfg = {"log": {"loglevel": "warning"}, "inbounds": [
        {"tag": "reality", "port": 443, "protocol": "vless", "settings": {"clients": [], "decryption": "none"},
         "streamSettings": {"network": "tcp", "security": "reality", "realitySettings": reality}},
        {"tag": "xhttp", "port": 2053, "protocol": "vless", "settings": {"clients": [], "decryption": "none"},
         "streamSettings": {"network": "xhttp", "security": "reality", "realitySettings": reality, "xhttpSettings": {"path": path}}},
        {"tag": "ss", "port": 8388, "protocol": "shadowsocks", "settings": {"method": "2022-blake3-aes-128-gcm", "password": psk,
         "network": "tcp,udp", "clients": [{"password": key(), "email": "reserved"}]}}],
        "outbounds": [{"protocol": "freedom"}]}
    with open(CONF, "w") as f: json.dump(cfg, f, indent=2)
    os.chmod(CONF, 0o644)
    conf = open("/etc/amnezia/amneziawg/awg0.conf").read()
    params = {}
    for line in conf.splitlines():
        k, _, v = line.partition(" = ")
        if k in ("Jc", "Jmin", "Jmax", "S1", "S2", "H1", "H2", "H3", "H4"): params[k] = int(v)
    info = {"address": ADDRESS, "port": 443, "flow": "xtls-rprx-vision", "security": "reality", "sni": SNI,
            "publicKey": pub, "shortId": short, "fingerprint": "chrome",
            "xhttp": {"port": 2053, "path": path},
            "ss": {"port": 8388, "method": "2022-blake3-aes-128-gcm", "password": psk},
            "awg": {"serverKey": run("awg", "show", "awg0", "public-key").strip(), "endpoint": ADDRESS + ":443", "params": params}}
    with open(INFO, "w") as f: json.dump(info, f)
    os.chmod(INFO, 0o600)
info = json.load(open(INFO))
info.update(id=NODE_ID, name=NAME, tokenHash=hashlib.sha256(TOKEN.encode()).hexdigest())
with open("/tmp/node.json", "w") as f: json.dump(info, f)
os.chmod("/tmp/node.json", 0o644)
