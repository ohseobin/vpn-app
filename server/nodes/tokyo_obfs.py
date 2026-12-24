#!/usr/bin/env python3
"""도쿄: Hysteria2 + Salamander 난독화 입구(UDP 8444)를 추가한다. 여러 번 실행해도 된다."""
import copy, json, secrets, shutil, subprocess, time

CONF = "/usr/local/etc/xray/config.json"
cfg = json.load(open(CONF))

# 노로그: 접속 기록(어디에 접속했는지)과 오류 기록을 모두 끈다
quiet = {"access": "none", "loglevel": "none"}
if cfg.get("log") != quiet:
    shutil.copy2(CONF, CONF + ".before-nolog")
    cfg["log"] = quiet
    with open(CONF, "w") as f:
        json.dump(cfg, f, indent=2)
    subprocess.run(["systemctl", "restart", "xray"])
    time.sleep(3)
    if subprocess.run(["systemctl", "is-active", "--quiet", "xray"]).returncode:
        shutil.copy2(CONF + ".before-nolog", CONF)
        subprocess.run(["systemctl", "restart", "xray"])
        raise SystemExit("실패: 이전 설정으로 되돌림")
print("성공: 접속 기록 끄기")
hy = next((i for i in cfg["inbounds"] if i.get("tag") == "hy2"), None)
if hy and not any(i.get("tag") == "hy2obfs" for i in cfg["inbounds"]):
    shutil.copy2(CONF, CONF + ".before-obfs")
    ob = copy.deepcopy(hy)
    ob.update(tag="hy2obfs", port=8444)
    ob["settings"]["clients"] = []
    ob["streamSettings"]["finalmask"] = {"udp": [{"type": "salamander", "settings": {"password": secrets.token_urlsafe(18)}}]}
    cfg["inbounds"].append(ob)
    with open(CONF, "w") as f:
        json.dump(cfg, f, indent=2)
    subprocess.run(["systemctl", "restart", "xray"])
    time.sleep(3)
    if subprocess.run(["systemctl", "is-active", "--quiet", "xray"]).returncode:
        shutil.copy2(CONF + ".before-obfs", CONF)
        subprocess.run(["systemctl", "restart", "xray"])
        raise SystemExit("실패: 이전 설정으로 되돌림")
    print("성공: Hysteria2 난독화 (UDP 8444)")
