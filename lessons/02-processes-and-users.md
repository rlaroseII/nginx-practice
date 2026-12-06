---
title: Processes, users and permissions
section: Management
learn: master and workers, the user directive, worker_processes, file permissions, SELinux types
lab: clean
---
# Processes, users and permissions

NGINX is running on lb. See who runs what, change the number of workers,
and serve files the workers are allowed to read.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
systemctl enable -q --now nginx
```

## Who runs what
`ps -o user,pid,ppid,cmd -C nginx`: the master runs as root, the workers as `nginx` (the `user` directive at the top of nginx.conf). Then `Enter`.

> The master needs root to open ports below 1024 and read the private
> keys; it does no request work. Workers run as the `user` directive's
> user: every file NGINX serves must be readable by that user, and every
> folder on the way to it must let them through (x).

## Two workers
Set `worker_processes` to 2, and reload. `ps` should show two worker processes.

> `worker_processes auto;` (the default here) means one per CPU. Each
> worker handles many connections at once (`worker_connections` in
> `events {}`): NGINX does not need a process per connection.

```hint
`worker_processes` is in nginx.conf's main context. `ps -C nginx -o user,pid,cmd` shows the master and its workers.
```

```check
# why: the running master does not have exactly two worker processes (reloaded?)
[ "$(ps --ppid "$(cat /run/nginx.pid)" -o cmd= | grep -c 'worker process')" = 2 ]
```

```solution
sed -i 's/^worker_processes.*/worker_processes 2;/' /etc/nginx/nginx.conf
nginx -t -q && systemctl reload nginx
```

## Files it may read
Serve `/srv/site` for `site.lab.example`: its `index.html` says `site works`. Files 644, folders 755, owned by root. SELinux must allow it too: label `/srv/site` with a rule (`semanage fcontext`) so a relabel keeps it.

> On RHEL, nginx runs as SELinux type httpd_t and may read files of type
> httpd_sys_content_t (/usr/share/nginx/html, /var/www). A folder made in
> /srv gets var_t: the permissions say yes, SELinux says no, and the
> client gets 403. `ls -Z`, then `ausearch -m AVC -ts recent`.

```hint
Three things must allow it: a `root` for the server, the worker's user reaching the files (modes), and the SELinux type for web content (`ls -Z`; a rule, then restorecon).
```

```check host=app
# why: site.lab.example does not serve site works (the error log says whether it is the root, the modes or SELinux)
curl -s --max-time 5 -H 'Host: site.lab.example' http://lb/ | grep -qx 'site works'
```

```solution
mkdir -p /srv/site
echo 'site works' > /srv/site/index.html
chmod 755 /srv/site
chmod 644 /srv/site/index.html
semanage fcontext -a -t httpd_sys_content_t '/srv/site(/.*)?'
restorecon -R /srv/site
cat > /etc/nginx/conf.d/site.conf <<'X'
server {
    listen 80;
    server_name site.lab.example;
    root /srv/site;
    index index.html;
}
X
nginx -t -q && systemctl reload nginx
```

## Not readable, on purpose
Make `/srv/site/secret.html` (any text) readable by root only (600). From app it should now get 403, and the error log says why.

> `tail /var/log/nginx/error.log`: "Permission denied" with the path. The
> worker, not root, opens the file.

```hint
chmod takes the mode in octal; the worker runs as nginx, not root. The error log says permission denied.
```

```check host=app
# why: secret.html does not get 403 from app
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: site.lab.example' http://lb/secret.html)" = 403 ]
```

```solution
echo secret > /srv/site/secret.html
chmod 600 /srv/site/secret.html
restorecon /srv/site/secret.html
```
