#!/usr/bin/env bash
# sudo bash hop.sh : UDP 20000-20200을 Hysteria2 입구(8443, 8444)로 넘긴다. 여러 번 실행해도 된다.
set -euo pipefail
command -v iptables >/dev/null || { apt-get update; apt-get install -y iptables; }
cat > /usr/local/sbin/vpn-hop <<'RULES'
#!/bin/sh
for t in iptables ip6tables; do
  # 예전에 다른 포트로 넘기던 규칙은 지운다
  for p in 443 8443; do
    [ $p = HY_PORT ] && continue
    while $t -t nat -D PREROUTING -p udp --dport 20000:20100 -m addrtype --dst-type LOCAL -j REDIRECT --to-ports $p 2>/dev/null; do :; done
  done
  for r in 20000:20100/HY_PORT 20101:20200/8444; do
    a="PREROUTING -p udp --dport ${r%/*} -m addrtype --dst-type LOCAL -j REDIRECT --to-ports ${r#*/}"
    $t -t nat -C $a 2>/dev/null || $t -t nat -A $a
  done
done
RULES
sed -i "s/HY_PORT/${HY_PORT:-8443}/g" /usr/local/sbin/vpn-hop
chmod 755 /usr/local/sbin/vpn-hop
cat > /etc/systemd/system/vpn-hop.service <<'UNIT'
[Unit]
After=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/vpn-hop
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable vpn-hop >/dev/null 2>&1 && systemctl restart vpn-hop
touch /etc/vpn-hop
echo "성공: 포트 호핑 (UDP 20000-20200)"

# BBR: 손실이 있는 해외망에서 TCP 속도를 올린다.
modprobe tcp_bbr || true
printf 'net.core.default_qdisc=fq\nnet.ipv4.tcp_congestion_control=bbr\n' > /etc/sysctl.d/99-bbr.conf
sysctl -p /etc/sysctl.d/99-bbr.conf || echo "BBR 설정은 건너뜀"
