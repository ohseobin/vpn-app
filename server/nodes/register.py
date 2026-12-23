#!/usr/bin/env python3
"""도쿄 서버: /tmp/node.json 을 /etc/vpn-nodes.json 에 등록한다."""
import json, os
new = json.load(open("/tmp/node.json"))
path = "/etc/vpn-nodes.json"
all_ = json.load(open(path)) if os.path.exists(path) else []
all_ = [n for n in all_ if n["id"] != new["id"]] + [new]
with open(path, "w") as f: json.dump(all_, f, indent=2)
os.chmod(path, 0o600)
print("등록:", new["name"])
