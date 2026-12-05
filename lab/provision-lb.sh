#!/bin/sh
# lb (lab/up runs it once, as root): NGINX and the tools the lessons use,
# installed but NGINX not started; SELinux enforcing and firewalld running,
# as on a real server. Nothing the lessons would have you do.
set -e
grep -q 'app.lab.example' /etc/hosts ||
    printf '192.168.160.10 lb.lab.example lb\n192.168.160.20 app.lab.example app\n' >> /etc/hosts
dnf -y -q install nginx httpd-tools openssl curl nmap-ncat python3 man-pages man-db \
    bash-completion firewalld policycoreutils-python-utils setroubleshoot-server >/dev/null
# the stream module (TCP and UDP load balancing): its own package on RHEL
dnf -y -q install nginx-mod-stream >/dev/null 2>&1 || dnf -y -q install nginx-all-modules >/dev/null 2>&1 || true
systemctl disable --now nginx >/dev/null 2>&1 || true
systemctl enable --now firewalld
