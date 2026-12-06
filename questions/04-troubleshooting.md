---
exam: Troubleshooting
count: 27
minutes: 45
pass: 70
lab: clean
host: lb
---
Practice for the Troubleshooting exam: configuration errors, logs,
upstreams, permissions, certificates. Questions, and tasks on lb: each
task's site is already there and broken, in its own file in conf.d (`s`
opens a shell; tasks are graded at the end). The lab CA for HTTPS is
`/etc/pki/nginx/quiz-ca.crt`, its key in `private/`.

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
mkdir -p /srv/quiz/perm /srv/quiz/static/static
echo 'perm ok' > /srv/quiz/perm/index.html
chmod 700 /srv/quiz/perm
echo 'body { color: black; }' > /srv/quiz/static/static/site.css
semanage fcontext -a -t httpd_sys_content_t '/srv/quiz(/.*)?' 2>/dev/null || true
restorecon -R /srv/quiz
P=/etc/pki/nginx
mkdir -p $P/private /root/quiz-ca
cd /root/quiz-ca
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=Quiz CA" \
    -keyout $P/private/quiz-ca.key -out $P/quiz-ca.crt 2>/dev/null
: > index.txt
echo 1000 > serial
printf '[ca]\ndefault_ca=d\n[d]\ndir=.\ndatabase=./index.txt\nnew_certs_dir=.\nserial=./serial\ndefault_md=sha256\npolicy=p\ncopy_extensions=copy\n[p]\ncommonName=supplied\n' > ca.cnf
openssl req -newkey rsa:2048 -nodes -subj /CN=exp.lab.example -addext subjectAltName=DNS:exp.lab.example \
    -keyout $P/private/exp.key -out exp.csr 2>/dev/null
openssl ca -batch -config ca.cnf -cert $P/quiz-ca.crt -keyfile $P/private/quiz-ca.key \
    -startdate 20200101000000Z -enddate 20210101000000Z -in exp.csr -out $P/exp.crt -notext 2>/dev/null
chmod 600 $P/private/*.key
C=/etc/nginx/conf.d
printf 'server {\n    listen 80;\n    server_name perm.lab.example;\n    root /srv/quiz/perm;\n}\n' > $C/perm.conf
printf 'upstream quizpool {\n    server app:8092;\n    server app:8093;\n}\nserver {\n    listen 80;\n    server_name pool.lab.example;\n    location / {\n        proxy_pass http://quizpool;\n    }\n}\n' > $C/pool.conf
printf 'server {\n    listen 80;\n    server_name slow.lab.example;\n    location / {\n        proxy_read_timeout 1s;\n        proxy_pass http://app:8084;\n    }\n}\n' > $C/slow.conf
printf 'server {\n    listen 80;\n    server_name upload.lab.example;\n    client_max_body_size 1k;\n    location / {\n        proxy_pass http://backend;\n    }\n}\n' > $C/upload.conf
printf 'server {\n    listen 80;\n    server_name static.lab.example;\n    root /srv/quiz/static;\n    location /static/ {\n    }\n    location ~ \\.css$ {\n        proxy_pass http://backend;\n    }\n}\n' > $C/static.conf
printf 'server {\n    listen 80;\n    server_name ip.lab.example;\n    location / {\n        proxy_pass http://app:8082;\n    }\n}\n' > $C/ip.conf
printf 'server {\n    listen 443 ssl;\n    server_name exp.lab.example;\n    ssl_certificate %s/exp.crt;\n    ssl_certificate_key %s/private/exp.key;\n    default_type text/plain;\n    return 200 "exp ok\\n";\n}\n' $P $P > $C/exp.conf
nginx -t -q && systemctl reload nginx
```

## After editing a file, `systemctl reload nginx` reports success but nothing changes. What should you check first?
- [x] nginx -t, and the error log: a failed reload keeps the old configuration running
- [ ] Restart the server
- [ ] Clear the browser cache only
- [ ] Reinstall NGINX

> systemctl reload sends HUP and returns; the master logs the error and
> keeps the old configuration.

## `nginx -t` says: `"proxy_pass" directive is not allowed here in /etc/nginx/conf.d/a.conf:3`. What is wrong?
- [x] proxy_pass is in a context where it is not valid, such as directly in server {}
- [ ] The upstream does not exist
- [ ] The file has the wrong permissions
- [ ] NGINX lacks the proxy module

> proxy_pass belongs in location (or if in location, limit_except).

## `nginx -t`: `unknown directive "stream"`. What is likely?
- [ ] stream is spelled wrong
- [x] The stream module is not loaded (nginx-mod-stream) or the block is inside http {}
- [ ] stream needs a server_name
- [ ] NGINX must be restarted, not reloaded

> On RHEL install nginx-mod-stream; it adds the load_module line. Inside
> http {} the message is "directive is not allowed here".

## `nginx -t`: `bind() to 0.0.0.0:8080 failed (98: Address already in use)`. What next?
- [x] Find what holds the port: ss -ltnp 'sport = :8080'
- [ ] Add `reuseport`
- [ ] Open the port in the firewall
- [ ] Set the SELinux boolean httpd_can_network_connect

> 98 is EADDRINUSE: another process (or a second listen) has the port.

## On RHEL, NGINX fails to start listening on 8090: `bind() ... failed (13: Permission denied)`, running as root. Why?
- [ ] The port needs a firewall rule
- [x] SELinux: 8090 is not an http_port_t port; `semanage port -a -t http_port_t -p tcp 8090`
- [ ] Ports above 8080 need a license
- [ ] The nginx user cannot bind

> Permission denied on bind as root points at SELinux; check
> `ausearch -m avc -ts recent`.

## The error log shows `connect() to 192.168.160.20:8081 failed (13: Permission denied) while connecting to upstream`. What is the fix on RHEL?
- [x] setsebool -P httpd_can_network_connect on
- [ ] Open 8081 in lb's firewall
- [ ] Run NGINX as root
- [ ] chmod the upstream

> SELinux stops httpd_t from connecting out unless the boolean is on.

## The error log shows `connect() failed (111: Connection refused) while connecting to upstream`. What does it say?
- [ ] SELinux refused the connection
- [x] Nothing listens on that address and port (or a firewall rejects it)
- [ ] The upstream is too slow
- [ ] The upstream's certificate is wrong

> 111 is ECONNREFUSED. A timeout (110) means no answer at all, often a
> firewall that drops.

## Clients get 504 Gateway Timeout from a proxied location. What does NGINX say happened?
- [ ] The backend refused the connection
- [x] The backend did not answer in time (proxy_connect_timeout / proxy_read_timeout)
- [ ] The client was too slow
- [ ] The request was too large

> 502: the backend answered wrongly or could not be reached; 504: it
> took too long.

## Clients get `upstream sent too big header while reading response header from upstream` and 502. What helps?
- [x] Larger proxy_buffer_size (and proxy_buffers)
- [ ] Larger client_max_body_size
- [ ] Larger worker_connections
- [ ] proxy_http_version 1.1

> The backend's headers (often big cookies) do not fit the first buffer.

## The error log: `no live upstreams while connecting to upstream`. What does it mean?
- [ ] The upstream block is empty
- [x] Every server in the pool is marked unavailable after failures
- [ ] DNS for the upstream failed
- [ ] The upstream has no zone

> max_fails/fail_timeout marked them all down; NGINX answers 502 until
> fail_timeout passes.

## `worker_connections are not enough` in the error log. What is the fix?
- [x] Raise worker_connections (and the open files limit, worker_rlimit_nofile)
- [ ] Lower keepalive_timeout to 0
- [ ] Add another upstream server
- [ ] Raise client_max_body_size

> Each proxied request uses two connections: client and upstream.

## `too many open files` in the error log. Which directive raises the workers' limit?
- [ ] worker_connections
- [x] worker_rlimit_nofile
- [ ] open_file_cache
- [ ] worker_processes

> Or LimitNOFILE= in the systemd unit.

## A server block for `www.example.com` exists, but requests for it get another site. Possible causes? (Choose two.)
- [x] The request's Host header does not match its server_name
- [x] Its listen address/port differs from the one the request came in on
- [ ] Its file name sorts after the other site's
- [ ] It has no access_log

> NGINX picks by listen first, then server_name; with no match it uses
> the port's default server.

## A redirect sends clients to `http://backend/login` instead of the public name. What fixes it?
- [x] proxy_set_header Host $host; (or proxy_redirect for the Location header)
- [ ] proxy_buffering off;
- [ ] server_name_in_redirect on;
- [ ] return 301 $scheme://backend;

> The backend built the URL from the Host NGINX sent: $proxy_host by default.

## How do you see how NGINX picks locations for one request, step by step?
- [ ] nginx -T
- [x] A debug error log (error_log ... debug, NGINX built --with-debug) or debug_connection for one client
- [ ] access_log with the combined format
- [ ] stub_status

> nginx -V shows --with-debug; RHEL's nginx has it.

## A file returns 404 but exists on disk. What do you check? (Choose two.)
- [x] The error log line: it shows the full path NGINX tried
- [x] root vs alias in the matching location
- [ ] worker_processes
- [ ] The cache

> "open() "/usr/share/nginx/html/x/y" failed (2: No such file or directory)".

## Which shows whether a request came from the cache?
- [ ] The error log
- [x] $upstream_cache_status in the log or an added header
- [ ] stub_status
- [ ] nginx -T

> HIT, MISS, EXPIRED, BYPASS...

## Which command shows the certificates a server sends and why a client refuses them?
- [x] openssl s_client -connect host:443 -servername name
- [ ] openssl x509 -in cert.pem -noout -text
- [ ] curl -I http://host
- [ ] nginx -T

> -servername sends SNI, so the right server block's certificate comes
> back; "Verify return code" tells why it fails.

## `nginx -t`: `SSL_CTX_use_PrivateKey ... key values mismatch`. What is wrong?
- [x] The key does not belong to the certificate
- [ ] The certificate has expired
- [ ] The key's permissions are too open
- [ ] The chain is in the wrong order

> Compare `openssl x509 -noout -pubkey -in crt` with `openssl pkey
> -pubout -in key`.

## Browsers accept a site but some clients (curl, Java) say `unable to get local issuer certificate`. Why?
- [ ] The certificate expired
- [x] The intermediate certificate is not in the ssl_certificate file
- [ ] TLS 1.3 is off
- [ ] The key is too short

> Browsers often have or fetch the intermediate; other clients do not.

## Task: forbidden. `perm.lab.example` answers 403. Make it serve `perm ok` (do not move the files, do not run NGINX as root).

```check host=app
curl -s --max-time 5 -H 'Host: perm.lab.example' http://lb/ | grep -qx 'perm ok'
```

```solution
chmod 755 /srv/quiz/perm
```

## Task: a dead pool. `pool.lab.example` answers 502. It should balance across app2 and app3.

```check host=app
r=$(for i in $(seq 6); do curl -s --max-time 5 -H 'Host: pool.lab.example' http://lb/; done | sort -u | tr '\n' ' ')
[ "$r" = 'served by app2 served by app3 ' ]
```

```solution
sed -i 's/app:8092/app:8082/; s/app:8093/app:8083/' /etc/nginx/conf.d/pool.conf
nginx -t -q && systemctl reload nginx
```

## Task: too slow. `slow.lab.example/slow?s=3` gets 504. Make requests that take up to 10 seconds succeed.

```check host=app
curl -s --max-time 15 -H 'Host: slow.lab.example' 'http://lb/slow?s=3' | grep -q 'slowly'
```

```solution
sed -i 's/proxy_read_timeout 1s;/proxy_read_timeout 15s;/' /etc/nginx/conf.d/slow.conf
nginx -t -q && systemctl reload nginx
```

## Task: uploads. `upload.lab.example` must accept uploads up to 2 MB.

```check host=app
head -c 1500000 /dev/zero > /tmp/up.$$
r=$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 --data-binary @/tmp/up.$$ -H 'Host: upload.lab.example' http://lb/)
rm -f /tmp/up.$$
[ "$r" = 200 ]
```

```solution
sed -i 's/client_max_body_size 1k;/client_max_body_size 2m;/' /etc/nginx/conf.d/upload.conf
nginx -t -q && systemctl reload nginx
```

## Task: the stylesheet. `static.lab.example/static/site.css` should come from `/srv/quiz/static/static/site.css`, but the app servers answer instead. Fix it without removing the `.css` location (other CSS still goes to the app).

```check host=app
curl -s --max-time 5 -H 'Host: static.lab.example' http://lb/static/site.css | grep -q 'color: black' &&
curl -s --max-time 5 -H 'Host: static.lab.example' http://lb/other.css | grep -q '^served by app'
```

```solution
sed -i 's|location /static/ {|location ^~ /static/ {|' /etc/nginx/conf.d/static.conf
nginx -t -q && systemctl reload nginx
```

## Task: who asked. The app behind `ip.lab.example` sees only lb's address. Pass the client's address in `X-Real-IP` and `X-Forwarded-For`.

```check host=app
h=$(curl -s --max-time 5 -H 'Host: ip.lab.example' http://lb/headers)
printf '%s\n' "$h" | grep -qi '^x-real-ip: [0-9]' && printf '%s\n' "$h" | grep -qi '^x-forwarded-for: [0-9]'
```

```solution
sed -i 's|proxy_pass http://app:8082;|proxy_pass http://app:8082;\n        proxy_set_header X-Real-IP $remote_addr;\n        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;|' /etc/nginx/conf.d/ip.conf
nginx -t -q && systemctl reload nginx
```

## Task: expired. Clients refuse `https://exp.lab.example`: its certificate expired. Give it a new one from the quiz CA, for `exp.lab.example` (subjectAltName too), valid for a year, keeping the same file names.

```check
curl -s --max-time 5 --cacert /etc/pki/nginx/quiz-ca.crt --resolve exp.lab.example:443:127.0.0.1 https://exp.lab.example/ | grep -qx 'exp ok'
```

```solution
cd /etc/pki/nginx
openssl req -new -key private/exp.key -subj /CN=exp.lab.example -addext subjectAltName=DNS:exp.lab.example -out /tmp/exp.csr
openssl x509 -req -in /tmp/exp.csr -CA quiz-ca.crt -CAkey private/quiz-ca.key -CAcreateserial \
    -days 365 -copy_extensions copy -out exp.crt 2>/dev/null
nginx -t -q && systemctl reload nginx
```
