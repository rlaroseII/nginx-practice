---
title: Server blocks and the default server
section: Web server
learn: server_name, root, listen default_server, how NGINX picks a server
lab: clean
---
# Server blocks and the default server

Two sites on one address, told apart by the Host header, and a default
for requests that name neither.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
for s in a b; do
    mkdir -p /srv/$s
    echo "site $s" > /srv/$s/index.html
done
semanage fcontext -a -t httpd_sys_content_t '/srv/(a|b)(/.*)?'
restorecon -R /srv/a /srv/b
systemctl enable -q --now nginx
```

> For each request NGINX first picks the `listen` that matches the
> address and port, then among those servers the one whose `server_name`
> matches the Host header: an exact name first, then the longest name
> starting with `*`, then the longest ending with `*`, then the first
> regular expression (`~`) that matches. No match: the default server for
> that address and port, which is the first one defined there unless one
> says `listen 80 default_server;`.

## Two sites
Serve `/srv/a` as `a.lab.example` and `/srv/b` as `b.lab.example`, each in its own file in `conf.d`.

```hint
Two server blocks with different `server_name`s and `root`s, each in its own .conf file in conf.d.
```

```check host=app
# why: a.lab.example and b.lab.example do not serve site a and site b
curl -s --max-time 5 -H 'Host: a.lab.example' http://lb/ | grep -qx 'site a' &&
curl -s --max-time 5 -H 'Host: b.lab.example' http://lb/ | grep -qx 'site b'
```

```solution
for s in a b; do
    printf 'server {\n    listen 80;\n    server_name %s.lab.example;\n    root /srv/%s;\n}\n' "$s" "$s" > /etc/nginx/conf.d/$s.conf
done
nginx -t -q && systemctl reload nginx
```

## Unknown names get 404
A request for any other name (or for lb's address) should get `404` with the text `no such site`. Make a default server for that.

> `server_name _;` is only a name that matches nothing; what makes a
> server the default is `default_server` on its `listen`. nginx.conf on
> RHEL already has a server with `server_name _` (the welcome page), but
> not marked default: yours, marked, takes the unknown names.

```hint
One server per port is the default: the first, unless one says `default_server` on its `listen` line. `server_name _;` matches nothing on purpose.
```

```check host=app
# why: an unknown name, or lb's address, does not get 404 with: no such site
r=$(curl -s --max-time 5 -w ' %{http_code}' -H 'Host: nobody.lab.example' http://lb/)
[ "$r" = 'no such site
 404' ] && [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://lb/)" = 404 ]
```

```solution
cat > /etc/nginx/conf.d/00-default.conf <<'X'
server {
    listen 80 default_server;
    server_name _;
    return 404 "no such site\n";
}
X
nginx -t -q && systemctl reload nginx
```

## Names with a wildcard
Make `*.b.lab.example` (any name ending in `.b.lab.example`) serve site b too.

```hint
A `server_name` takes several names, and a * at the start of one.
```

```check host=app
# why: www.b.lab.example does not serve site b
curl -s --max-time 5 -H 'Host: www.b.lab.example' http://lb/ | grep -qx 'site b'
```

```solution
sed -i 's/server_name b.lab.example;/server_name b.lab.example *.b.lab.example;/' /etc/nginx/conf.d/b.conf
nginx -t -q && systemctl reload nginx
```
