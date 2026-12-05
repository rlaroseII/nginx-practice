#!/bin/sh
# app (lab/up runs it once, as root, after copying lab-app.py to
# /usr/local/bin): the backends as a service, the ports open, and the
# tools the lessons' checks use from here (curl, openssl, ncat, python3).
set -e
grep -q 'lb.lab.example' /etc/hosts ||
    printf '192.168.160.10 lb.lab.example lb\n192.168.160.20 app.lab.example app\n' >> /etc/hosts
dnf -y -q install python3 curl openssl nmap-ncat >/dev/null
chmod 755 /usr/local/bin/lab-app.py
restorecon /usr/local/bin/lab-app.py 2>/dev/null || true
cat > /etc/systemd/system/lab-app.service <<'EOF'
[Unit]
Description=The NGINX lab's backends (lab-app.py)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/python3 /usr/local/bin/lab-app.py
DynamicUser=yes
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now lab-app
if systemctl is-active -q firewalld; then
    firewall-cmd -q --permanent --add-port=8081-8085/tcp --add-port=9001-9002/tcp \
        --add-port=5301-5302/udp
    firewall-cmd -q --reload
fi
sleep 1
curl -fs http://127.0.0.1:8081/ >/dev/null || { echo "lab-app did not start" >&2; exit 1; }
