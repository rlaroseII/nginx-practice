---
title: Locations, and which one wins
section: Web server
learn: = exact, ^~ prefix, ~ regex, the longest prefix, add_header inheritance
lab: clean
---
# Locations, and which one wins

Within a server, `location` blocks decide what happens to each request by
its path (the URI). Several locations often match the same path, and which
one wins follows fixed rules, a favourite exam topic. A server for
`loc.lab.example` is ready in `/etc/nginx/conf.d/loc.conf`: everything
answers `prefix`, and the server adds the header `X-Site`. You will add
locations and predict which one answers.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
cat > /etc/nginx/conf.d/loc.conf <<'X'
server {
    listen 80;
    server_name loc.lab.example;
    add_header X-Site loc always;

    location / {
        return 200 "prefix\n";
    }
}
X
systemctl enable -q --now nginx
systemctl reload nginx
```

> How NGINX picks a location: an exact match (`location = /x`) wins at
> once. Otherwise it finds the longest matching prefix; if that prefix
> was written `^~`, it wins. Otherwise the regular expressions (`~`, or
> `~*` ignoring case) are tried in the order they are written, and the
> first that matches wins; if none does, the longest prefix does.

## An exact match
Make the path `/status`, exactly, answer `exact`. An exact match is checked first and wins outright, which also makes it the fastest. Check it yourself: `curl -H 'Host: loc.lab.example' http://127.0.0.1/status` prints exact, but `/status/x` still prints prefix.

> `location = /status { return 200 "exact\n"; }`. The `=` means only
> this exact path, nothing below it. Use it for paths hit on every page
> view, such as `/` or a health check.

```hint
Location modifiers: `=` exact, `^~` prefix that stops the search, `~` and `~*` regular expressions, none for a plain prefix.
```

```check host=app
# why: /status does not answer exact, or /status/x does not still answer prefix
[ "$(curl -s --max-time 5 -H 'Host: loc.lab.example' http://lb/status)" = exact ] &&
[ "$(curl -s --max-time 5 -H 'Host: loc.lab.example' http://lb/status/x)" = prefix ]
```

```solution
sed -i 's|^    location / {|    location = /status {\n        return 200 "exact\\n";\n    }\n\n    location / {|' /etc/nginx/conf.d/loc.conf
nginx -t -q && systemctl reload nginx
```

## A regular expression
Make any path ending in `.css` answer `regex`, and any path ending in `.php` get 403. Regular-expression locations match by pattern rather than by prefix. Check it yourself: `/x/site.css` prints regex, and `/index.php` gets 403.

> `location ~ PATTERN` is a case-sensitive regular expression, `~*`
> ignores case. `$` anchors the end of the path and `\.` is a literal
> dot:
>
> ```
> location ~ \.css$ { return 200 "regex\n"; }
> location ~ \.php$ { return 403; }
> ```
>
> Regular expressions are tried in the order they appear in the file,
> and the first that matches wins, so order matters among them.

```hint
A `~` location takes a regular expression; anchor it at the end of the URI. The dot needs a backslash.
```

```check host=app
# why: a .css URI does not answer regex, or a .php URI does not get 403
[ "$(curl -s --max-time 5 -H 'Host: loc.lab.example' http://lb/a/b.css)" = regex ] &&
[ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: loc.lab.example' http://lb/x.php)" = 403 ]
```

```solution
sed -i 's|^    location / {|    location ~ \\.css$ {\n        return 200 "regex\\n";\n    }\n\n    location ~ \\.php$ {\n        return 403;\n    }\n\n    location / {|' /etc/nginx/conf.d/loc.conf
nginx -t -q && systemctl reload nginx
```

## A prefix that beats the regex
Make everything under `/static/` answer `static`, even `/static/site.css`, which the `.css` regex would otherwise take. Check it yourself: `curl -H 'Host: loc.lab.example' http://127.0.0.1/static/site.css` prints static.

> A plain `location /static/` would lose to the `.css` regex. `^~` stops
> the regex search when this prefix is the longest match.

```hint
A matching regex beats a plain prefix, unless the prefix has the modifier that stops the search.
```

```check host=app
# why: /static/site.css does not answer static, or other .css no longer answers regex
[ "$(curl -s --max-time 5 -H 'Host: loc.lab.example' http://lb/static/site.css)" = static ] &&
[ "$(curl -s --max-time 5 -H 'Host: loc.lab.example' http://lb/other/site.css)" = regex ]
```

```solution
sed -i 's|^    location / {|    location ^~ /static/ {\n        return 200 "static\\n";\n    }\n\n    location / {|' /etc/nginx/conf.d/loc.conf
nginx -t -q && systemctl reload nginx
```

## The header that disappears
Under `/api/`, answer `api` and add the response header `X-Api: yes`, and keep sending `X-Site` there too. This step is about an inheritance rule that surprises almost everyone. Check it yourself: `curl -i -H 'Host: loc.lab.example' http://127.0.0.1/api/` shows both X-Api and X-Site.

> Add `add_header X-Api yes;` in the location alone, and `X-Site` stops:
> a location with any add_header of its own inherits none from the
> server. Say both in the location (or none there).

```hint
add_header is inherited only by a location that has no add_header of its own: the location must repeat the server's.
```

```check host=app
# why: /api/ does not answer api with both X-Api: yes and X-Site: loc
h=$(curl -s -D - -o /dev/null --max-time 5 -H 'Host: loc.lab.example' http://lb/api/x)
printf '%s' "$h" | grep -qi '^X-Api: yes' && printf '%s' "$h" | grep -qi '^X-Site: loc' &&
[ "$(curl -s --max-time 5 -H 'Host: loc.lab.example' http://lb/api/x)" = api ]
```

```solution
sed -i 's|^    location / {|    location /api/ {\n        add_header X-Site loc always;\n        add_header X-Api yes always;\n        return 200 "api\\n";\n    }\n\n    location / {|' /etc/nginx/conf.d/loc.conf
nginx -t -q && systemctl reload nginx
```
