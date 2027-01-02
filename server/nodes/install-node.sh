#!/usr/bin/env bash
# sudo bash install-node.sh ID 이름 공인IP 토큰 API주소
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
cd "$(dirname "$0")"
if ! swapon --show | grep -q .; then
  fallocate -l 1G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
apt-get update
apt-get install -y software-properties-common curl unzip "linux-headers-$(uname -r)"
bash -c "$(curl -fsSL https://github.com/XTLS/Xray-install/raw/main/install-release.sh)" @ install --version v26.12.22
add-apt-repository -y ppa:amnezia/ppa
apt-get install -y amneziawg iptables
modprobe amneziawg
DIR=/etc/amnezia/amneziawg
mkdir -p $DIR && chmod 700 $DIR
if [ ! -f $DIR/awg0.conf ]; then
  umask 077
  IF=$(ip route show default | awk '{print $5; exit}')
  R() { shuf -i "$1-$2" -n 1; }
  S1=$(R 15 100); S2=$(R 15 100); while [ $((S1+56)) -eq "$S2" ]; do S2=$(R 15 100); done
  cat > $DIR/awg0.conf <<CONF
[Interface]
PrivateKey = $(awg genkey)
Address = 10.66.0.1/16
ListenPort = 443
MTU = 1280
Jc = 5
Jmin = 8
Jmax = 80
S1 = $S1
S2 = $S2
H1 = $(R 100 500000000)
H2 = $(R 500000001 1000000000)
H3 = $(R 1000000001 1500000000)
H4 = $(R 1500000001 2000000000)
PostUp = sysctl -w net.ipv4.ip_forward=1; iptables -t nat -A POSTROUTING -s 10.66.0.0/16 -o $IF -j MASQUERADE; iptables -A FORWARD -i awg0 -o awg0 -j DROP; iptables -A FORWARD -i awg0 -j ACCEPT; iptables -A FORWARD -o awg0 -j ACCEPT
PostDown = iptables -t nat -D POSTROUTING -s 10.66.0.0/16 -o $IF -j MASQUERADE; iptables -D FORWARD -i awg0 -o awg0 -j DROP; iptables -D FORWARD -i awg0 -j ACCEPT; iptables -D FORWARD -o awg0 -j ACCEPT
CONF
  umask 022
fi
# 싱가포르는 Hysteria2가 UDP 443을 쓰고 AmneziaWG는 51443으로 옮긴다. 다른 서버는 그대로.
if [ "$1" = sg ]; then AWG_PORT=51443; export HY_PORT=443; else AWG_PORT=443; export HY_PORT=8443; fi
sed -i "s/^ListenPort = .*/ListenPort = $AWG_PORT/" $DIR/awg0.conf
systemctl enable awg-quick@awg0 && systemctl restart awg-quick@awg0
bash wg.sh
bash hop.sh
python3 node_setup.py "$1" "$2" "$3" "$4"
mkdir -p /opt/vpn && cp node_sync.py /opt/vpn/
(umask 077; printf 'API=%s\nNODE_TOKEN=%s\n' "$5" "$4" > /etc/vpn-node.env)
cat > /etc/systemd/system/vpn-node.service <<UNIT
[Unit]
After=network-online.target
[Service]
EnvironmentFile=/etc/vpn-node.env
ExecStart=/usr/bin/python3 /opt/vpn/node_sync.py
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable vpn-node && systemctl restart vpn-node xray
sleep 3
systemctl is-active xray awg-quick@awg0 vpn-node
