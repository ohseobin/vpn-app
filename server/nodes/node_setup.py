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
    cfg = {"log": {"access": "none", "loglevel": "none"}, "inbounds": [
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

# Hysteria2: 도메인이 없으므로 직접 만든 인증서를 쓰고, 앱은 지문(pin)으로 확인한다
cfg = json.load(open(CONF))
# 노로그: 접속 기록과 오류 기록을 끈다 (install-node.sh가 뒤에서 xray를 다시 시작한다)
cfg["log"] = {"access": "none", "loglevel": "none"}
with open(CONF, "w") as f: json.dump(cfg, f, indent=2)
if not any(i.get("tag") == "hy2" for i in cfg["inbounds"]):
    crt, keyf = "/usr/local/etc/xray/hy2.crt", "/usr/local/etc/xray/hy2.key"
    run("openssl", "req", "-x509", "-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-nodes", "-keyout", keyf,
        "-out", crt, "-days", "3650", "-subj", "/CN=node.bluepine", "-addext", "subjectAltName=DNS:node.bluepine")
    os.chmod(crt, 0o644)
    os.chmod(keyf, 0o644)
    pin = hashlib.sha256(subprocess.run(["openssl", "x509", "-in", crt, "-outform", "der"], check=True, capture_output=True).stdout).hexdigest()
    obfs = secrets.token_urlsafe(18)
    for tag, port in (("hy2", 8443), ("hy2obfs", 8444)):
        stream = {"network": "hysteria", "security": "tls", "hysteriaSettings": {"version": 2},
                  "tlsSettings": {"alpn": ["h3"], "certificates": [{"certificateFile": crt, "keyFile": keyf}]}}
        if tag == "hy2obfs": stream["finalmask"] = {"udp": [{"type": "salamander", "settings": {"password": obfs}}]}
        cfg["inbounds"].append({"tag": tag, "port": port, "protocol": "hysteria", "settings": {"version": 2, "clients": []}, "streamSettings": stream})
    with open(CONF, "w") as f: json.dump(cfg, f, indent=2)
    info.update(hysteria={"port": 8443, "sni": "node.bluepine", "pin": pin},
                hyobfs={"port": 8444, "sni": "node.bluepine", "pin": pin, "password": obfs})
    with open(INFO, "w") as f: json.dump(info, f)
# 싱가포르: Hysteria2는 UDP 443, AmneziaWG는 51443 (install-node.sh, hop.sh와 같은 값)
hy_port, awg_port = (443, 51443) if NODE_ID == "sg" else (8443, 443)
for i in cfg["inbounds"]:
    if i.get("tag") == "hy2": i["port"] = hy_port
with open(CONF, "w") as f: json.dump(cfg, f, indent=2)
info["hysteria"]["port"] = hy_port
info["awg"]["endpoint"] = f"{ADDRESS}:{awg_port}"
with open(INFO, "w") as f: json.dump(info, f)
if os.path.exists("/etc/wireguard/wg0.pub"):
    info["wg"] = {"serverKey": open("/etc/wireguard/wg0.pub").read().strip(), "endpoint": ADDRESS + ":51820"}
    with open(INFO, "w") as f: json.dump(info, f)
if os.path.exists("/etc/vpn-hop") and "hysteria" in info:
    info["hysteria"]["hop"], info["hyobfs"]["hop"] = "20000-20100", "20101-20200"
    with open(INFO, "w") as f: json.dump(info, f)
info.update(id=NODE_ID, name=NAME, tokenHash=hashlib.sha256(TOKEN.encode()).hexdigest())
with open("/tmp/node.json", "w") as f: json.dump(info, f)
os.chmod("/tmp/node.json", 0o644)
