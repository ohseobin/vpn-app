#!/bin/bash
# 맥에서 실행: 싱가포르·미국·아일랜드 서버를 설치하고 도쿄에 등록한다. 여러 번 실행해도 된다.
set -e
cd ~/Downloads
API=https://bluepine-note.duckdns.org:8443
TOKYO=52.193.167.241
findkey() { ls LightsailDefaultKey-$1*.pem 2>/dev/null | head -1; }
TK=$(findkey ap-northeast-1)
for r in ap-northeast-1 ap-southeast-1 us-west-2 eu-west-1; do
  [ -n "$(findkey $r)" ] || { echo "SSH 키가 없어요: $r (AWS에서 다운로드)"; exit 1; }
  chmod 600 "$(findkey $r)"
done
O="-o StrictHostKeyChecking=accept-new"
scp $O -i "$TK" vpn-nodes.zip ubuntu@$TOKYO:/tmp/
ssh $O -i "$TK" ubuntu@$TOKYO 'rm -rf ~/up && mkdir ~/up && cd ~/up && python3 -m zipfile -e /tmp/vpn-nodes.zip . && sudo cp /opt/vpn/app.py /opt/vpn/app.py.bak && sudo cp app.py verify.py site_lang.py globe.py country.py /opt/vpn/ && (sudo curl -fsSL --retry 2 -o /opt/vpn/country.dat https://github.com/v2fly/geoip/releases/latest/download/geoip.dat && sudo chmod 644 /opt/vpn/country.dat || echo "나라 표시는 나중에 다시") && sudo python3 tokyo_obfs.py && sudo bash wg.sh && sudo bash hop.sh && sudo systemctl restart vpn-api && sleep 3 && systemctl is-active vpn-api'

ssh $O -i "$TK" ubuntu@$TOKYO 'sudo python3 ~/up/cdn.py && sudo systemctl restart vpn-api' || echo "CDN은 나중에 다시"

setup() { # ID 이름 IP 리전
  echo "== $2 설치 중 (몇 분 걸려요) =="
  K=$(findkey $4); TOKEN=$(openssl rand -hex 32)
  scp $O -i "$K" vpn-nodes.zip ubuntu@$3:/tmp/
  # 이미 설치된 서버는 기존 토큰을 다시 쓴다
  ssh $O -i "$K" ubuntu@$3 "T=\$(sudo sed -n 's/^NODE_TOKEN=//p' /etc/vpn-node.env 2>/dev/null); rm -rf ~/node && mkdir ~/node && cd ~/node && python3 -m zipfile -e /tmp/vpn-nodes.zip . && sudo bash install-node.sh $1 '$2' $3 \${T:-$TOKEN} $API"
  scp $O -i "$K" ubuntu@$3:/tmp/node.json ./node-$1.json
  scp $O -i "$TK" node-$1.json ubuntu@$TOKYO:/tmp/node.json
  ssh $O -i "$TK" ubuntu@$TOKYO 'sudo python3 ~/up/register.py && rm -f /tmp/node.json'
  rm -f node-$1.json
}
setup sg Singapore 13.212.215.142 ap-southeast-1
setup us 'United States' 52.38.37.11 us-west-2
setup ie Ireland 34.243.62.139 eu-west-1
echo "완료"
