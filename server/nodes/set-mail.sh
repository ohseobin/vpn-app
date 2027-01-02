#!/bin/bash
# 맥에서 실행: 인증 메일을 보낼 Proton 주소를 도쿄 서버에 저장한다. SMTP 토큰은 화면에 보이지 않는다.
set -e
cd ~/Downloads
KEY=$(ls LightsailDefaultKey-ap-northeast-1*.pem | head -1)
read -r -p "보내는 주소 (예: noreply@delistapp.com): " MAIL
read -r -s -p "Proton SMTP 토큰: " PASS; echo
printf 'SMTP_HOST=smtp.protonmail.ch\nSMTP_USER=%s\nSMTP_PASS=%s\n' "$MAIL" "${PASS// /}" | ssh -i "$KEY" ubuntu@52.193.167.241 'sudo sh -c "umask 077; cat > /etc/vpn-mail.env; mkdir -p /etc/systemd/system/vpn-api.service.d; printf \"[Service]\nEnvironmentFile=/etc/vpn-mail.env\n\" > /etc/systemd/system/vpn-api.service.d/mail.conf; systemctl daemon-reload; systemctl restart vpn-api" && sleep 3 && systemctl is-active vpn-api'
echo "완료. 사이트에서 가입해 메일이 오는지 확인하세요."
