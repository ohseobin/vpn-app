#!/usr/bin/env bash
# sudo bash wg.sh : 일반 WireGuard(UDP 51820)를 켠다. 여러 번 실행해도 된다.
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive
command -v wg >/dev/null || { apt-get update; apt-get install -y wireguard-tools iptables; }
mkdir -p /etc/wireguard && chmod 700 /etc/wireguard
if [ ! -f /etc/wireguard/wg0.conf ]; then
  umask 077
  IF=$(ip route show default | awk '{print $5; exit}')
  cat > /etc/wireguard/wg0.conf <<CONF
[Interface]
PrivateKey = $(wg genkey)
Address = 10.67.0.1/16
ListenPort = 51820
MTU = 1280
PostUp = sysctl -w net.ipv4.ip_forward=1; iptables -t nat -A POSTROUTING -s 10.67.0.0/16 -o $IF -j MASQUERADE; iptables -A FORWARD -i wg0 -o wg0 -j DROP; iptables -A FORWARD -i wg0 -j ACCEPT; iptables -A FORWARD -o wg0 -j ACCEPT
PostDown = iptables -t nat -D POSTROUTING -s 10.67.0.0/16 -o $IF -j MASQUERADE; iptables -D FORWARD -i wg0 -o wg0 -j DROP; iptables -D FORWARD -i wg0 -j ACCEPT; iptables -D FORWARD -o wg0 -j ACCEPT
CONF
fi
systemctl enable wg-quick@wg0 >/dev/null 2>&1
systemctl is-active --quiet wg-quick@wg0 || systemctl start wg-quick@wg0
wg show wg0 public-key > /etc/wireguard/wg0.pub
echo "성공: WireGuard (UDP 51820)"
