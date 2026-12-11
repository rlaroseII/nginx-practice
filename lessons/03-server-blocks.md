---
title: Server blocks and the default server
section: Web server
learn: server_name, root, listen default_server, how NGINX picks a server
lab: clean
---
# Server blocks and the default server

One address can host many sites. NGINX tells them apart by the Host header
each request carries, matched against the `server_name` of each server
block, and a request whose name matches no server goes to the default
server for that address and port. In this lesson: two sites, a default
that catches everything else, and a wildcard name.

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
Serve the folder `/srv/a` as `a.lab.example` and `/srv/b` as `b.lab.example`, each site in its own file in `conf.d`. Same address, same port, two sites: the Host header decides. Check it yourself: `curl -H 'Host: a.lab.example' http://127.0.0.1/` and the same for b return different pages.

> Two server blocks that differ only in `server_name` and `root`:
>
> ```
> server {
>     listen 80;
>     server_name a.lab.example;
>     root /srv/a;
> }
> ```
>
> and the same for b in a second file. Remember the SELinux label for
> folders in /srv (as in the last lesson), and `nginx -t` before the
> reload.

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
Make a default server: any request for another name, or for lb's bare address, gets `404` with the text `no such site`. Without one, unknown names land on whichever server happens to be first, which may show a site to people who should not reach it. Check it yourself: `curl -i -H 'Host: nothing.example' http://127.0.0.1/` shows 404 and no such site.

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
Make `*.b.lab.example`, any name ending in `.b.lab.example`, serve site b too. Wildcards let one server answer for many subdomains. Check it yourself: `curl -H 'Host: x.b.lab.example' http://127.0.0.1/` returns site b's page.

> `server_name` takes several names on one line, so add it beside the
> existing one: `server_name b.lab.example *.b.lab.example;`. A `*` may
> only stand at the start or the end of a name, as a whole part
> (`*.example.com`, `www.example.*`). For anything else use a regular
> expression: `server_name ~^(?<user>.+)\.b\.lab\.example$;`.
>
> Note that `*.b.lab.example` does not match `b.lab.example` itself; the
> special form `.b.lab.example` matches both.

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
