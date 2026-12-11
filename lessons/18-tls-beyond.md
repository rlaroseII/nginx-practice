---
title: TLS to the backend, passthrough, client certificates
section: TLS
learn: proxy_ssl_verify, ssl_preread passthrough, ssl_verify_client, mutual TLS
lab: clean
---
# TLS to the backend, passthrough, client certificates

app also serves HTTPS on port 8443 (`served by app-tls`), with a
certificate for `app.lab.example` from the lab's own certificate authority
(CA). In this lesson lb encrypts its own traffic to app and checks app's
certificate (end-to-end TLS), passes TLS through without decrypting it,
and then asks clients for certificates of their own (mutual TLS).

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
firewall-cmd -q --permanent --add-port=8444/tcp --add-port=8445/tcp
firewall-cmd -q --reload
semanage permissive -a httpd_t
mkdir -p /etc/pki/nginx/private
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj /CN=lb.lab.example \
    -addext subjectAltName=DNS:lb.lab.example,DNS:lb \
    -keyout /etc/pki/nginx/private/lb.key -out /etc/pki/nginx/lb.crt 2>/dev/null
chmod 600 /etc/pki/nginx/private/lb.key
```

> This lesson's lb runs NGINX's SELinux domain permissive, so the new
> ports bind; the subject is TLS. Three ways TLS meets a proxy:
> termination (lb decrypts; lesson 17), end-to-end or re-encryption (lb
> decrypts, then encrypts again to the backend), and passthrough (lb
> never decrypts: it reads only the name the client asks for, in the TLS
> hello, and forwards the bytes).

## Trust the lab's CA
Fetch the lab CA's certificate from app (`curl http://app:8081/_admin/ca.pem`) and save it as `/etc/pki/nginx/lab-ca.crt`. Trusting a CA means trusting every certificate it signs. Check it yourself: `curl --cacert /etc/pki/nginx/lab-ca.crt https://app.lab.example:8443/` on lb works, without `-k`.

> `curl -o /etc/pki/nginx/lab-ca.crt http://app:8081/_admin/ca.pem`.
> `openssl x509 -in /etc/pki/nginx/lab-ca.crt -noout -subject -issuer`
> shows a CA's subject and issuer are the same: it signed itself, as
> root CAs do. Fetching a CA over plain HTTP is fine in a lab; on a real
> network, get it by a channel you trust.

```hint
curl's `-o` saves the answer to a file. Then curl's `--cacert` uses it to check app's certificate.
```

```check
# why: curl with /etc/pki/nginx/lab-ca.crt cannot verify app's certificate
curl -s --max-time 5 --cacert /etc/pki/nginx/lab-ca.crt https://app.lab.example:8443/ | grep -qx 'served by app-tls'
```

```solution
curl -s -o /etc/pki/nginx/lab-ca.crt http://app:8081/_admin/ca.pem
```

## End to end, verified
Under `/secure/`, make lb proxy to `https://app:8443`, checking app's certificate against the lab CA, for the name `app.lab.example`. From app, `curl http://lb/secure/` says `served by app-tls`. Without verification, lb would happily talk to an impostor. Check it yourself: `curl -H 'Host: lb' http://127.0.0.1/secure/`.

> `proxy_ssl_verify on;` (off by default: NGINX would accept any
> certificate), `proxy_ssl_trusted_certificate` (the CA),
> `proxy_ssl_name app.lab.example;` (the name to check, and send as SNI
> with `proxy_ssl_server_name on;`). A wrong name or CA: 502, and the
> error log says "upstream SSL certificate verify error".

```hint
proxy_pass to https://, and the `proxy_ssl_*` directives: one turns checking on, one names the CA file, one the name to expect.
```

```check
# why: proxy_ssl_verify is not on, or /secure/ does not reach app-tls
nginx -T 2>/dev/null | grep -Eq '^[[:space:]]*proxy_ssl_verify[[:space:]]+on;' &&
curl -s --max-time 5 -H 'Host: lb' http://127.0.0.1/secure/ | grep -qx 'served by app-tls'
```

```solution
sed -i 's|^    location / {|    location /secure/ {\n        proxy_pass https://app:8443;\n        proxy_ssl_verify on;\n        proxy_ssl_trusted_certificate /etc/pki/nginx/lab-ca.crt;\n        proxy_ssl_name app.lab.example;\n        proxy_ssl_server_name on;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Passthrough
On TCP port 8444, pass TLS through to `app:8443` without decrypting it. lb never holds app's key, which some compliance rules require. From app, `openssl s_client -connect lb:8444 -servername app.lab.example` should show app's own certificate. Check it yourself: on lb, `openssl s_client -connect 127.0.0.1:8444 -servername app.lab.example </dev/null 2>/dev/null | grep subject` names app.lab.example.

> A `stream` server (top level of nginx.conf, as in lesson 12) with
> `proxy_pass app:8443;`. To send different names to different backends
> on one port: `ssl_preread on;` and a `map $ssl_preread_server_name
> ...`. lb cannot see or change the requests: no headers, no caching, no
> path routing.

```hint
A stream server can read the name the client asks for without decrypting (`ssl_preread on;`) and pass the bytes on with proxy_pass.
```

```check host=app
# why: lb:8444 does not hand app's own certificate through
echo | timeout 5 openssl s_client -connect lb:8444 -servername app.lab.example 2>/dev/null |
    grep -Eq '^subject=.*CN ?= ?app\.lab\.example'
```

```solution
mkdir -p /etc/nginx/stream.d
cat > /etc/nginx/stream.d/passthrough.conf <<'X'
server {
    listen 8444;
    ssl_preread on;
    proxy_pass app:8443;
}
X
grep -q '^stream {' /etc/nginx/nginx.conf || printf '\nstream {\n    include /etc/nginx/stream.d/*.conf;\n}\n' >> /etc/nginx/nginx.conf
nginx -t -q && systemctl reload nginx
```

## Clients prove who they are
Make a CA for clients (`/etc/pki/nginx/clients-ca.crt`, its key beside it in `private/`), and from it a certificate for `CN=ops`: `/root/client.crt` and `/root/client.key`. Then a server on port 8445 (TLS, with lb's certificate) that requires a client certificate from that CA and answers `hello CN=ops` (`$ssl_client_s_dn`). Check it yourself: `curl -k --cert /root/client.crt --key /root/client.key https://127.0.0.1:8445/`, and without them a 400.

> Making the CA and the client's certificate, in /etc/pki/nginx:
>
> ```
> openssl req -x509 -newkey rsa:2048 -nodes -days 365 \
>     -keyout private/clients-ca.key -out clients-ca.crt -subj /CN=clients-ca
> openssl req -newkey rsa:2048 -nodes -keyout /root/client.key \
>     -out /root/client.csr -subj /CN=ops
> openssl x509 -req -in /root/client.csr -CA clients-ca.crt \
>     -CAkey private/clients-ca.key -days 365 -out /root/client.crt
> ```
>
> Then in the server: `ssl_client_certificate` (the CA that clients'
> certificates must come from) and `ssl_verify_client on;` (`optional`
> would let the request in and set `$ssl_client_verify`). Without a
> certificate the client gets 400 "No required SSL certificate was
> sent". Mutual TLS: each side proves itself.

```hint
Make the CA, then a key, a request and a certificate signed with it (`openssl x509 -req -CA ... -CAkey ...`). The server: `ssl_verify_client on;` and `ssl_client_certificate`.
```

```check
# why: 8445 does not refuse a client without a certificate (400) and greet CN=ops with one
[ "$(curl -sk -o /dev/null -w '%{http_code}' --max-time 5 https://127.0.0.1:8445/)" = 400 ] &&
curl -sk --max-time 5 --cert /root/client.crt --key /root/client.key https://127.0.0.1:8445/ | grep -qx 'hello CN=ops'
```

```solution
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj "/CN=Lab clients CA" \
    -keyout /etc/pki/nginx/private/clients-ca.key -out /etc/pki/nginx/clients-ca.crt 2>/dev/null
openssl req -newkey rsa:2048 -nodes -subj /CN=ops -keyout /root/client.key -out /root/client.csr 2>/dev/null
openssl x509 -req -in /root/client.csr -CA /etc/pki/nginx/clients-ca.crt \
    -CAkey /etc/pki/nginx/private/clients-ca.key -CAcreateserial -days 365 -out /root/client.crt 2>/dev/null
chmod 600 /root/client.key /etc/pki/nginx/private/clients-ca.key
cat > /etc/nginx/conf.d/mtls.conf <<'X'
server {
    listen 8445 ssl;
    server_name lb.lab.example;
    ssl_certificate /etc/pki/nginx/lb.crt;
    ssl_certificate_key /etc/pki/nginx/private/lb.key;
    ssl_client_certificate /etc/pki/nginx/clients-ca.crt;
    ssl_verify_client on;
    default_type text/plain;
    return 200 "hello $ssl_client_s_dn\n";
}
X
nginx -t -q && systemctl reload nginx
```
