#!/bin/bash
set -e
cd ~/Downloads
KEY=$(ls LightsailDefaultKey-ap-northeast-1*.pem | head -1)
chmod 600 "$KEY"
scp -i "$KEY" vpn-sni.zip ubuntu@52.193.167.241:/tmp/
ssh -i "$KEY" ubuntu@52.193.167.241 'rm -rf ~/sni && mkdir ~/sni && cd ~/sni && python3 -m zipfile -e /tmp/vpn-sni.zip . && sudo cp /opt/vpn/app.py /opt/vpn/app.py.bak && sudo cp app.py /opt/vpn/app.py && sudo python3 sni.py && sudo systemctl restart vpn-api && sleep 3 && systemctl is-active xray vpn-api'
