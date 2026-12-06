---
title: Restricting access
section: Traffic control
learn: allow and deny, limit_except, auth_basic and htpasswd, denying by URI
lab: clean
---
# Restricting access

The pool `backend` is ready behind lb. Restrict who may reach what: by
address, by method, by password, by path.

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
```

> allow/deny rules are read in order, the first match wins, and they work
> in http, server and location. `limit_except GET { deny all; }` allows
> GET (and with it HEAD) and applies its rules to every other method.
> auth_basic sends the password in the clear on every request: only over
> HTTPS outside a lab. When both apply, `satisfy any` lets either an
> allowed address or a password in; `satisfy all` (the default) needs both.

## Not from app
Under `/admin/`, refuse app's address (`192.168.160.20`) with 403; everyone else may in. (`getent hosts app` shows the address.)

```hint
`allow` and `deny` are read in order and the first that matches wins.
```

```check host=app
# why: app is not refused /admin/ with 403, or is refused everything else
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/admin/)" = 403 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/)" = 200 ]
```

```solution
ip=$(getent hosts app | awk '{ print $1; exit }')
sed -i "s|^    location / {|    location /admin/ {\n        deny $ip;\n        allow all;\n        proxy_pass http://backend;\n    }\n\n    location / {|" /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## Read only
Under `/api/`, allow only GET (and HEAD); any other method gets 403.

```hint
`limit_except METHOD { ... }`: the rules inside apply to every other method. Allowing GET allows HEAD.
```

```check host=app
# why: a POST to /api/ does not get 403, or a GET does not get 200
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -X POST -d x=1 http://lb/api/x)" = 403 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/api/x)" = 200 ]
```

```solution
sed -i 's|^    location / {|    location /api/ {\n        limit_except GET {\n            deny all;\n        }\n        proxy_pass http://backend;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## A password
Under `/private/`, ask for a user name and password: the user `ops`, password `Practice-2026`, in `/etc/nginx/.htpasswd` (bcrypt: `htpasswd -c -B`). The file readable by root and the nginx group only.

> The workers read the password file, so it must be readable by the
> nginx user (group), and not by everyone.

```hint
`htpasswd` (httpd-tools) makes the file. `auth_basic` (a realm) and `auth_basic_user_file` in the location. The worker reads the file: group nginx.
```

```check host=app
# why: /private/ does not ask (401) and let ops in with Practice-2026 only
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/private/)" = 401 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -u ops:Practice-2026 http://lb/private/)" = 200 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -u ops:wrong http://lb/private/)" = 401 ]
```

```solution
htpasswd -b -c -B /etc/nginx/.htpasswd ops Practice-2026
chown root:nginx /etc/nginx/.htpasswd
chmod 640 /etc/nginx/.htpasswd
sed -i 's|^    location / {|    location /private/ {\n        auth_basic "Private";\n        auth_basic_user_file /etc/nginx/.htpasswd;\n        proxy_pass http://backend;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```

## No hidden files
Any path with a part starting with a dot (`/.git/config`, `/a/.env`) gets 403, from anyone.

```hint
A regex location that matches a slash followed by a dot, anywhere in the URI, with `deny all;`.
```

```check host=app
# why: a path with a dot-part does not get 403, or an ordinary path is refused
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/.git/config)" = 403 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/a/.env)" = 403 ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/a/b)" = 200 ]
```

```solution
sed -i 's|^    location / {|    location ~ /\\. {\n        deny all;\n    }\n\n    location / {|' /etc/nginx/conf.d/lb.conf
nginx -t -q && systemctl reload nginx
```
