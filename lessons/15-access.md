---
title: Restricting access
section: Traffic control
learn: allow and deny, limit_except, auth_basic and htpasswd, denying by URI
lab: clean
---
# Restricting access

The pool `backend` is ready behind lb. Not every path is for everyone:
admin pages for some addresses only, an API others may read but not
change, a private area behind a password, and hidden files nobody should
fetch. In this lesson you restrict access by address, by method, by
password and by path.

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
Under `/admin/`, refuse app's address (`192.168.160.20`) with 403; everyone else may enter. Address rules are the simplest gate in front of admin pages. (`getent hosts app` shows the address.) Check it yourself: from lb, `curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: lb' http://127.0.0.1/admin/` is not 403, while the check from app gets 403.

> In the location:
>
> ```
> location /admin/ {
>     deny 192.168.160.20;
>     allow all;
>     proxy_pass http://backend;
> }
> ```
>
> Rules are read in order and the first match wins, so `deny` goes
> before `allow all`. Networks work too: `deny 192.168.160.0/24;`.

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
Under `/api/`, allow only the GET method (which also allows HEAD); any other method, such as POST or DELETE, gets 403. Check it yourself: `curl -s -o /dev/null -w '%{http_code}\n' -X POST -H 'Host: lb' http://127.0.0.1/api/` prints 403, and a plain GET does not.

> `limit_except` lists the methods allowed, and its block applies to all
> the others:
>
> ```
> location /api/ {
>     limit_except GET { deny all; }
>     proxy_pass http://backend;
> }
> ```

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
Under `/private/`, ask for a user name and password: the user `ops` with the password `Practice-2026`, stored in `/etc/nginx/.htpasswd` with bcrypt (`htpasswd -c -B`). The file must be readable by root and the nginx group only. Check it yourself: `curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: lb' http://127.0.0.1/private/` prints 401, and with `-u ops:Practice-2026` it does not.

> `htpasswd` is in the httpd-tools package. `-c` creates the file (it
> replaces an existing one, so only for the first user), `-B` uses
> bcrypt:
>
> ```
> htpasswd -c -B /etc/nginx/.htpasswd ops
> chown root:nginx /etc/nginx/.htpasswd
> chmod 640 /etc/nginx/.htpasswd
> ```
>
> In the location:
>
> ```
> auth_basic "Private";
> auth_basic_user_file /etc/nginx/.htpasswd;
> ```
>
> The workers read the file, so the nginx group needs read access;
> others should have none.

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
Make any path with a part starting with a dot, such as `/.git/config` or `/a/.env`, get 403, from anyone. Deployed sites often leak `.git` folders and `.env` files full of secrets. Check it yourself: `curl -s -o /dev/null -w '%{http_code}\n' -H 'Host: lb' http://127.0.0.1/a/.env` prints 403.

> A regular expression location matches a `/.` anywhere in the path:
>
> ```
> location ~ /\. {
>     deny all;
> }
> ```
>
> Regular expressions win over ordinary prefixes, so this catches hidden
> files under every other location too (but not under a `^~` or `=`
> location).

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
