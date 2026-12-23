#!/bin/bash
# 위장 사이트 교체 + Hysteria2 추가
set -e
cd ~/Downloads
KEY=$(ls LightsailDefaultKey-ap-northeast-1*.pem | head -1)
chmod 600 "$KEY"
scp -i "$KEY" vpn-update2.zip ubuntu@52.193.167.241:/tmp/
ssh -i "$KEY" ubuntu@52.193.167.241 'rm -rf ~/up && mkdir ~/up && cd ~/up && python3 -m zipfile -e /tmp/vpn-update2.zip . && sudo cp /opt/vpn/app.py /opt/vpn/app.py.bak && sudo cp app.py /opt/vpn/app.py && { sudo python3 sni.py || echo "위장 사이트는 그대로 둠"; } && sudo python3 hy2.py && sudo systemctl restart vpn-api && sleep 3 && systemctl is-active xray vpn-api awg-quick@awg0'
