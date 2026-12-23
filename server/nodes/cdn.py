#!/usr/bin/env python3
"""도쿄: Cloudflare 뒤로 들어오는 입구(TCP 2083, XHTTP+TLS)를 추가한다. 여러 번 실행해도 된다."""
import json, os, pwd, secrets, shutil, subprocess, time

DOMAIN, PORT = "cdn.delistapp.com", 2083
CONF, DIR = "/usr/local/etc/xray/config.json", "/usr/local/etc/xray"
user = subprocess.run(["systemctl", "show", "xray", "-p", "User", "--value"], capture_output=True, text=True).stdout.strip() or "root"

if not os.path.exists(f"/etc/letsencrypt/live/{DOMAIN}/fullchain.pem"):
    if subprocess.run(["certbot", "certonly", "--standalone", "-n", "--agree-tos", "--register-unsafely-without-email", "-d", DOMAIN]).returncode:
        raise SystemExit(f"CDN 건너뜀: {DOMAIN} 인증서를 못 받았어요 (Cloudflare에 DNS가 있는지 확인)")
hook = "/etc/letsencrypt/renewal-hooks/deploy/cdn-cert.sh"
os.makedirs(os.path.dirname(hook), exist_ok=True)
with open(hook, "w") as f:
    f.write(f"""#!/bin/sh
install -m 644 /etc/letsencrypt/live/{DOMAIN}/fullchain.pem {DIR}/cdn.crt
install -m 600 -o {user} /etc/letsencrypt/live/{DOMAIN}/privkey.pem {DIR}/cdn.key
systemctl restart xray
""")
os.chmod(hook, 0o755)
subprocess.run([hook], check=True)

cfg = json.load(open(CONF))
if not any(i.get("tag") == "cdn" for i in cfg["inbounds"]):
    shutil.copy2(CONF, CONF + ".before-cdn")
    cfg["inbounds"].append({"tag": "cdn", "port": PORT, "protocol": "vless",
        "settings": {"clients": [], "decryption": "none"},
        "streamSettings": {"network": "xhttp", "security": "tls",
            "tlsSettings": {"serverName": DOMAIN, "alpn": ["h2", "http/1.1"],
                "certificates": [{"certificateFile": DIR + "/cdn.crt", "keyFile": DIR + "/cdn.key"}]},
            "xhttpSettings": {"path": "/" + secrets.token_hex(8)}}})
    with open(CONF, "w") as f:
        json.dump(cfg, f, indent=2)
    subprocess.run(["systemctl", "restart", "xray"])
    time.sleep(3)
    if subprocess.run(["systemctl", "is-active", "--quiet", "xray"]).returncode:
        shutil.copy2(CONF + ".before-cdn", CONF)
        subprocess.run(["systemctl", "restart", "xray"])
        raise SystemExit("실패: 이전 설정으로 되돌림")
print("성공: CDN 우회 (TCP 2083)")
