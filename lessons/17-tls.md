---
title: HTTPS
section: TLS
learn: a key and certificate, listen 443 ssl, ssl_protocols, a redirect, protecting the key
lab: clean
---
# HTTPS

The pool `backend` is ready behind lb, over plain HTTP. In this lesson lb
terminates TLS: clients speak HTTPS to lb, which decrypts, and lb speaks
plain HTTP to the backends on the private network. You make a key and a
certificate, serve HTTPS with them, allow only current versions of TLS,
and send plain HTTP visitors to HTTPS.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
setsebool -P httpd_can_network_connect on
mkdir -p /var/cache/nginx
semanage fcontext -a -t httpd_cache_t '/var/cache/nginx(/.*)?' 2>/dev/null || true
restorecon -R /var/cache/nginx
cat > /etc/nginx/conf.d/lb.conf <<'X'
upstream backend {
    server app:8081;
    server app:8082;
    server app:8083;
}
server {
    listen 80;
    server_name lb lb.lab.example;
    location / {
        proxy_pass http://backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
X
systemctl enable -q --now nginx
systemctl reload nginx
# (the backends may still be down from an earlier lesson: wait for them)
for i in $(seq 45); do
    curl -fs -o /dev/null http://app:8081/ && curl -fs -o /dev/null http://app:8082/ &&
        curl -fs -o /dev/null http://app:8083/ && break
    sleep 2
done
firewall-cmd -q --permanent --add-service=https
firewall-cmd -q --reload
```

> TLS termination: HTTPS ends at lb (the backends see plain HTTP).
> End-to-end: lb decrypts and encrypts again to the backend (`proxy_pass
> https://...`, with `proxy_ssl_verify` to check its certificate).
> Passthrough: lb does not decrypt at all, it forwards the TCP stream
> (`stream` with `ssl_preread` to choose by name). A server certificate
> proves the server's name to the client; a client certificate (mTLS,
> `ssl_verify_client`) proves the client's to the server.

## A key and a certificate
Make a 2048-bit RSA key, `/etc/pki/nginx/private/lb.key`, and a self-signed certificate, `/etc/pki/nginx/lb.crt`, for `lb.lab.example` with `lb` as a second name, valid for a year. The key must be owned by root and readable by root only: anyone with it can pose as lb. Check it yourself: `openssl x509 -in /etc/pki/nginx/lb.crt -noout -subject -ext subjectAltName -dates`, and `ls -l /etc/pki/nginx/private/lb.key` shows -rw-------.

> `openssl req -x509 -newkey rsa:2048 -nodes -days 365 -keyout KEY -out
> CRT -subj /CN=lb.lab.example -addext
> subjectAltName=DNS:lb.lab.example,DNS:lb`. The master (root) reads the
> key at start, so 600 is enough. Anyone with the key can pose as lb.

```hint
`openssl req -x509 -newkey rsa:2048 -nodes` makes both at once; `-subj` gives the CN and `-addext subjectAltName=` the names. chmod the key.
```

```check
# why: the key is not root 600, or the certificate lacks the names, does not match the key, or is not for a year
k=/etc/pki/nginx/private/lb.key c=/etc/pki/nginx/lb.crt
[ "$(stat -c '%U %a' "$k")" = 'root 600' ] &&
openssl x509 -in "$c" -noout -ext subjectAltName 2>/dev/null | grep -q 'DNS:lb.lab.example' &&
[ "$(openssl x509 -in "$c" -noout -pubkey | sha256sum)" = "$(openssl pkey -in "$k" -pubout | sha256sum)" ]
```

```solution
mkdir -p /etc/pki/nginx/private
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -keyout /etc/pki/nginx/private/lb.key \
    -out /etc/pki/nginx/lb.crt -subj /CN=lb.lab.example \
    -addext subjectAltName=DNS:lb.lab.example,DNS:lb 2>/dev/null
chown root:root /etc/pki/nginx/private/lb.key
chmod 600 /etc/pki/nginx/private/lb.key
```

## HTTPS
Make lb's server also listen on port 443 with TLS, using that key and certificate. From app, `curl -k https://lb/` should reach the pool (`-k` because the certificate is self-signed, so no client trusts it yet). Check it yourself: `curl -k -H 'Host: lb' https://127.0.0.1/` names an app, and `ss -ltn | grep 443` shows the port.

> In lb's server block, beside the existing listen:
>
> ```
> listen 443 ssl;
> ssl_certificate     /etc/pki/nginx/lb.crt;
> ssl_certificate_key /etc/pki/nginx/private/lb.key;
> ```
>
> If app cannot connect, check that https is open in the firewall
> (`firewall-cmd --list-services`). `nginx -t` loads the key and the
> certificate, so a typo in a path or a key that does not match the
> certificate shows up there.

```hint
A second `listen` (443, with `ssl`) in the same server, and the two directives naming the certificate and the key. The firewall's https too.
```

```check host=app
# why: https://lb/ does not reach the pool (443 open, and listening with ssl?)
curl -sk --max-time 5 https://lb/ | grep -q '^served by app'
```

```solution
sed -i 's|^    server_name lb lb.lab.example;|    listen 443 ssl;\n    ssl_certificate /etc/pki/nginx/lb.crt;\n    ssl_certificate_key /etc/pki/nginx/private/lb.key;\n    server_name lb lb.lab.example;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Only TLS 1.2 and 1.3
Allow only TLS 1.2 and 1.3 on it. Older versions have known weaknesses, and auditors check this first. Check it yourself: `nginx -T | grep ssl_protocols`, and `openssl s_client -connect 127.0.0.1:443 -tls1_2 </dev/null` connects.

> `ssl_protocols TLSv1.2 TLSv1.3;` (`ssl_ciphers` picks the ciphers for
> 1.2; 1.3's are fixed). `openssl s_client -connect lb:443 -tls1_1` from
> app fails even before you set it: on RHEL the system-wide crypto policy
> (`update-crypto-policies --show`) already refuses TLS 1.1 for every
> program. Set ssl_protocols anyway: the exam asks about NGINX, and a
> policy can be changed under you.

```hint
One directive lists the protocols to allow.
```

```check
# why: ssl_protocols is not TLSv1.2 TLSv1.3, or a 1.2 or 1.3 handshake fails
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*ssl_protocols[[:space:]]+TLSv1\.2[[:space:]]+TLSv1\.3;' &&
echo | timeout 5 openssl s_client -connect 127.0.0.1:443 -tls1_2 2>/dev/null | grep -q 'BEGIN CERTIFICATE' &&
echo | timeout 5 openssl s_client -connect 127.0.0.1:443 -tls1_3 2>/dev/null | grep -q 'BEGIN CERTIFICATE'
```

```solution
sed -i 's|^    ssl_certificate_key /etc/pki/nginx/private/lb.key;|    ssl_certificate_key /etc/pki/nginx/private/lb.key;\n    ssl_protocols TLSv1.2 TLSv1.3;|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## HTTP goes to HTTPS
Plain HTTP requests for lb should get a permanent redirect (301) to the same URI over HTTPS. Visitors who type the name without https:// still end up encrypted. Check it yourself: `curl -i -H 'Host: lb' http://127.0.0.1/x` shows 301 and `Location: https://lb/x`.

> A server of its own on port 80: `return 301 https://$host$request_uri;`,
> and the TLS server on 443 only.

```hint
A server for port 80 alone whose only job is `return 301` to https, with the variables for the host and the full URI.
```

```check host=app
# why: http://lb/x?y=1 does not get a 301 to the same URI over https
[ "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 5 http://lb/x?y=1)" = '301 https://lb/x?y=1' ] &&
curl -sk --max-time 5 https://lb/ | grep -q '^served by app'
```

```solution
sed -i '/^    listen 80;$/d' /etc/nginx/conf.d/lb.conf
printf 'server {\n    listen 80;\n    server_name lb lb.lab.example;\n    return 301 https://$host$request_uri;\n}\n' > /etc/nginx/conf.d/lb-redirect.conf
nginx -t -q && systemctl reload nginx
```
