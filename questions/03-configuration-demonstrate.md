---
exam: Configuration: Demonstrate
count: 30
minutes: 45
pass: 70
lab: clean
host: lb
---
Practice for the Configuration: Demonstrate exam: limits, access control,
logging, certificates and HTTPS. Questions, and tasks on lb (`s` opens a
shell there; tasks are graded at the end). lb starts with NGINX running
and the pool `backend` (app1-3) in conf.d/lb.conf: proxy to it with
`proxy_pass http://backend;`.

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

## What is the difference between rate limiting and throttling in NGINX?
- [x] Rate limiting refuses requests over a rate (limit_req); throttling slows responses (limit_rate)
- [ ] They are two names for limit_req
- [ ] Throttling refuses requests; rate limiting slows them
- [ ] Rate limiting counts connections; throttling counts requests

> limit_req refuses (or delays, with burst) requests over the rate;
> limit_rate caps bytes per second per connection.

## `limit_req_zone $binary_remote_addr zone=one:10m rate=1r/s;` Why $binary_remote_addr rather than $remote_addr?
- [x] It is smaller (4 bytes for IPv4), so the zone holds more clients
- [ ] It includes the port
- [ ] $remote_addr cannot be used in zones
- [ ] It hides the address from the logs

> Same key, less memory per entry.

## What status does a request refused by limit_req get by default?
- [ ] 429
- [x] 503
- [ ] 403
- [ ] 509

> 503 unless `limit_req_status 429;` (or another code).

## `limit_req zone=one burst=5;` without nodelay. What happens to the 3 requests over the rate?
- [ ] They are refused at once
- [x] They wait in a queue and are passed on at the zone's rate
- [ ] They are sent to another server
- [ ] They are answered from the cache

> With `nodelay`, burst requests go through at once but still use the
> bucket; more than burst are refused.

## Which limits how many requests one client may have in progress at the same time?
- [ ] limit_req
- [x] limit_conn with limit_conn_zone
- [ ] worker_connections
- [ ] keepalive_requests

> `limit_conn_zone $binary_remote_addr zone=addr:10m;` and
> `limit_conn addr 1;`.

## Which caps a download at 100 KB per second after the first 1 MB?
- [x] limit_rate_after 1m; limit_rate 100k;
- [ ] limit_rate 100k 1m;
- [ ] limit_req rate=100k;
- [ ] client_body_buffer_size 100k;

> limit_rate is per connection; limit_rate_after leaves the start unlimited.

## What does `keepalive_timeout 15;` in http do?
- [ ] Closes upstream connections after 15 s
- [x] Keeps an idle client connection open for 15 s for its next request
- [ ] Limits a request to 15 s
- [ ] Sends a keepalive packet every 15 s

> 0 turns client keep-alive off; keepalive_requests caps requests per
> connection.

## How are `allow` and `deny` rules applied?
- [ ] The most specific address wins
- [x] In order; the first that matches decides
- [ ] deny always beats allow
- [ ] The last that matches decides

> `allow 10.0.0.0/8; deny all;` lets only 10/8 in.

## `limit_except GET { deny all; }` in a location. Which methods are allowed?
- [ ] GET only
- [x] GET and HEAD
- [ ] Every method except GET
- [ ] None

> Allowing GET allows HEAD too; the rules inside apply to every other
> method.

## Which directive pair turns on basic authentication?
- [x] auth_basic "Realm"; auth_basic_user_file /etc/nginx/.htpasswd;
- [ ] auth on; auth_file /etc/nginx/users;
- [ ] basic_auth /etc/nginx/.htpasswd;
- [ ] auth_request /login;

> The file comes from `htpasswd` (httpd-tools) or `openssl passwd`.
> auth_request is a different module: a subrequest decides.

## `satisfy any;` with allow/deny rules and auth_basic. Who gets in?
- [x] Clients from an allowed address, or clients with a valid password
- [ ] Only clients that pass both
- [ ] Everyone
- [ ] Only allowed addresses

> `satisfy all;` (the default) requires both.

## Which status does NGINX return when a request body is larger than client_max_body_size?
- [ ] 400
- [ ] 411
- [x] 413
- [ ] 507

> The default limit is 1m; 0 turns the check off.

## Which variables log how long the backend took and which backend answered? (Choose two.)
- [x] $upstream_response_time
- [x] $upstream_addr
- [ ] $request_length
- [ ] $connection

> $request_time is the whole request as the client saw it.

## Which log_format is predefined in NGINX?
- [ ] main
- [x] combined
- [ ] default
- [ ] standard

> combined is built in; `main` is defined in nginx.conf by the packages.

## In which contexts can access_log be set? (Choose two.)
- [x] server
- [x] location
- [ ] events
- [ ] upstream

> Also http, if in location, and limit_except. `access_log off;` stops it.

## Which error_log level logs the least?
- [ ] warn
- [ ] error
- [x] emerg
- [ ] notice

> debug, info, notice, warn, error, crit, alert, emerg: each logs itself
> and everything more severe. The default is error.

## Which file goes in ssl_certificate when the CA uses an intermediate certificate?
- [ ] Only the server certificate
- [x] The server certificate followed by the intermediate(s)
- [ ] The intermediate followed by the server certificate
- [ ] The root CA certificate

> The server's certificate first, then the chain. Clients that lack the
> intermediate fail with "unable to get local issuer certificate".

## Which permission is right for the private key on an NGINX server?
- [ ] 644, readable by the worker
- [x] 600 (or 640 for a group), owned by root: the master reads it
- [ ] 777
- [ ] 755

> The master (root) loads keys before starting workers.

## What is the difference between a server certificate and a client certificate?
- [x] A server certificate proves the server's name to clients; a client certificate proves a client to the server
- [ ] Client certificates are self-signed; server certificates are not
- [ ] They use different file formats
- [ ] Client certificates cannot be used with NGINX

> ssl_verify_client on; and ssl_client_certificate CA_FILE; ask clients
> for one (mutual TLS).

## Which defaults does NGINX 1.26 use for ssl_protocols?
- [ ] SSLv3 TLSv1 TLSv1.1 TLSv1.2
- [ ] TLSv1 TLSv1.1 TLSv1.2 TLSv1.3
- [x] TLSv1.2 TLSv1.3
- [ ] TLSv1.3 only

> Since 1.23.4 the default is TLSv1.2 TLSv1.3. RHEL's crypto policy may
> narrow it further.

## Which redirects all HTTP to HTTPS on the same host and URI?
- [x] return 301 https://$host$request_uri;
- [ ] rewrite ^ https://$host;
- [ ] proxy_pass https://$host;
- [ ] ssl_redirect on;

> In a server that listens on 80 only. $request_uri keeps the query.

## TLS termination, re-encryption, passthrough: which needs `ssl_preread`?
- [ ] Termination
- [ ] Re-encryption
- [x] Passthrough, to choose a backend by the name the client asks for
- [ ] All three

> stream { map $ssl_preread_server_name $b { ... } server { listen 443;
> ssl_preread on; proxy_pass $b; } }.

## For re-encryption, which directive makes NGINX check the backend's certificate?
- [ ] ssl_verify_client on;
- [x] proxy_ssl_verify on; (with proxy_ssl_trusted_certificate)
- [ ] proxy_ssl on;
- [ ] ssl_stapling on;

> proxy_ssl_verify is off by default: any certificate would be accepted.

## Task: a rate limit. Make `rl.lab.example` proxy to `backend`, allowing each client 1 request a second with a burst of 2 (nodelay), refused with 429.

```check host=app
r=$(for i in $(seq 8); do curl -s -o /dev/null -w '%{http_code}\n' --max-time 5 -H 'Host: rl.lab.example' http://lb/; done | sort -u | tr '\n' ' ')
[ "$r" = '200 429 ' ]
```

```solution
cat > /etc/nginx/conf.d/rl.conf <<'X'
limit_req_zone $binary_remote_addr zone=quizrl:10m rate=1r/s;
server {
    listen 80;
    server_name rl.lab.example;
    location / {
        limit_req zone=quizrl burst=2 nodelay;
        limit_req_status 429;
        proxy_pass http://backend;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: not from app. Make `deny.lab.example` proxy to `backend`, but refuse app's address (`getent hosts app`) with 403 under `/admin/`; everything else is open.

```check host=app
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: deny.lab.example' http://lb/admin/)" = 403 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: deny.lab.example' http://lb/x)" = 200 ]
```

```solution
ip=$(getent hosts app | awk '{ print $1; exit }')
cat > /etc/nginx/conf.d/deny.conf <<X
server {
    listen 80;
    server_name deny.lab.example;
    location /admin/ {
        deny $ip;
        allow all;
        proxy_pass http://backend;
    }
    location / {
        proxy_pass http://backend;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: a password. Make `auth.lab.example` proxy to `backend` and ask for a password: user `ops`, password `Practice-2026`, in `/etc/nginx/.quiz-htpasswd`.

```check host=app
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: auth.lab.example' http://lb/)" = 401 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -u ops:Practice-2026 -H 'Host: auth.lab.example' http://lb/)" = 200 ]
```

```solution
htpasswd -b -c -B /etc/nginx/.quiz-htpasswd ops Practice-2026
chown root:nginx /etc/nginx/.quiz-htpasswd
chmod 640 /etc/nginx/.quiz-htpasswd
cat > /etc/nginx/conf.d/auth.conf <<'X'
server {
    listen 80;
    server_name auth.lab.example;
    location / {
        auth_basic "Quiz";
        auth_basic_user_file /etc/nginx/.quiz-htpasswd;
        proxy_pass http://backend;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: read only. Make `ro.lab.example` proxy to `backend`, allowing only GET (and HEAD): a POST gets 403.

```check host=app
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -X POST -d a=1 -H 'Host: ro.lab.example' http://lb/)" = 403 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: ro.lab.example' http://lb/)" = 200 ]
```

```solution
cat > /etc/nginx/conf.d/ro.conf <<'X'
server {
    listen 80;
    server_name ro.lab.example;
    location / {
        limit_except GET {
            deny all;
        }
        proxy_pass http://backend;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: small bodies only. Make `up.lab.example` proxy to `backend`, refusing request bodies over 1 KB (a 2 KB POST gets 413).

```check host=app
head -c 2048 /dev/zero > /tmp/body.$$
r=$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 --data-binary @/tmp/body.$$ -H 'Host: up.lab.example' http://lb/)
rm -f /tmp/body.$$
[ "$r" = 413 ] && [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -d a=1 -H 'Host: up.lab.example' http://lb/)" = 200 ]
```

```solution
cat > /etc/nginx/conf.d/up.conf <<'X'
server {
    listen 80;
    server_name up.lab.example;
    client_max_body_size 1k;
    location / {
        proxy_pass http://backend;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: a log of its own. Make `log.lab.example` proxy to `backend` and log to `/var/log/nginx/quiz-access.log` with a format `quiz`: `$remote_addr $status $upstream_addr`.

```check
nginx -T 2>/dev/null | grep -Eq 'access_log[[:space:]]+/var/log/nginx/quiz-access.log[[:space:]]+quiz;' || exit 1
curl -s -o /dev/null --max-time 5 -H 'Host: log.lab.example' http://127.0.0.1/
sleep 0.5
tail -n 1 /var/log/nginx/quiz-access.log 2>/dev/null | grep -Eq '^[0-9a-f.:]+ 200 [0-9.]+:808[123]$'
```

```solution
cat > /etc/nginx/conf.d/log.conf <<'X'
log_format quiz '$remote_addr $status $upstream_addr';
server {
    listen 80;
    server_name log.lab.example;
    access_log /var/log/nginx/quiz-access.log quiz;
    location / {
        proxy_pass http://backend;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Task: HTTPS and a redirect. Make `tls.lab.example` answer over HTTPS (port 443, a self-signed certificate for it in /etc/pki/nginx) by proxying to `backend`, and redirect its HTTP requests (301) to HTTPS.

```check host=app
curl -sk --max-time 5 --resolve tls.lab.example:443:"$(getent hosts lb | awk '{ print $1; exit }')" https://tls.lab.example/ | grep -q '^served by app' &&
[ "$(curl -s -o /dev/null -w '%{http_code} %{redirect_url}' --max-time 5 -H 'Host: tls.lab.example' http://lb/a)" = '301 https://tls.lab.example/a' ]
```

```solution
mkdir -p /etc/pki/nginx/private
openssl req -x509 -newkey rsa:2048 -nodes -days 365 -subj /CN=tls.lab.example \
    -addext subjectAltName=DNS:tls.lab.example \
    -keyout /etc/pki/nginx/private/tls.key -out /etc/pki/nginx/tls.crt 2>/dev/null
chmod 600 /etc/pki/nginx/private/tls.key
cat > /etc/nginx/conf.d/tls.conf <<'X'
server {
    listen 80;
    server_name tls.lab.example;
    return 301 https://$host$request_uri;
}
server {
    listen 443 ssl;
    server_name tls.lab.example;
    ssl_certificate /etc/pki/nginx/tls.crt;
    ssl_certificate_key /etc/pki/nginx/private/tls.key;
    location / {
        proxy_pass http://backend;
    }
}
X
nginx -t -q && systemctl reload nginx
```
