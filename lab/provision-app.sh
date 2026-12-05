#!/bin/sh
# app (lab/up runs it once, as root, after copying lab-app.py to
# /usr/local/bin): the backends as a service, the ports open, the lab's CA
# and app's certificate for HTTPS on 8443, and the tools the lessons'
# checks use from here (curl, openssl, ncat, python3).
set -e
grep -q 'lb.lab.example' /etc/hosts ||
    printf '192.168.160.10 lb.lab.example lb\n192.168.160.20 app.lab.example app\n' >> /etc/hosts
dnf -y -q install python3 curl openssl nmap-ncat >/dev/null
chmod 755 /usr/local/bin/lab-app.py
restorecon /usr/local/bin/lab-app.py 2>/dev/null || true
id labapp >/dev/null 2>&1 || useradd -r -M -s /sbin/nologin labapp

# the lab's CA, and a certificate for app from it (HTTPS on 8443)
d=/etc/lab-app
mkdir -p "$d"
if [ ! -f "$d/app.crt" ]; then
    openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=NGINX lab CA" \
        -keyout "$d/ca.key" -out "$d/ca.crt" 2>/dev/null
    openssl req -newkey rsa:2048 -nodes -subj "/CN=app.lab.example" \
        -keyout "$d/app.key" -out "$d/app.csr" 2>/dev/null
    printf 'subjectAltName=DNS:app.lab.example,DNS:app\n' > "$d/app.ext"
    openssl x509 -req -in "$d/app.csr" -CA "$d/ca.crt" -CAkey "$d/ca.key" -CAcreateserial \
        -days 3650 -extfile "$d/app.ext" -out "$d/app.crt" 2>/dev/null
fi
chown -R labapp: "$d"
chmod 700 "$d"
chmod 600 "$d"/*.key

cat > /etc/systemd/system/lab-app.service <<'EOF'
[Unit]
Description=The NGINX lab's backends (lab-app.py)
After=network-online.target
Wants=network-online.target

[Service]
ExecStart=/usr/bin/python3 /usr/local/bin/lab-app.py
User=labapp
Restart=always
RestartSec=2

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable --now lab-app
systemctl restart lab-app
if systemctl is-active -q firewalld; then
    firewall-cmd -q --permanent --add-port=8081-8085/tcp --add-port=8443/tcp \
        --add-port=9001-9002/tcp --add-port=5301-5302/udp
    firewall-cmd -q --reload
fi
sleep 1
curl -fs http://127.0.0.1:8081/ >/dev/null || { echo "lab-app did not start" >&2; exit 1; }
