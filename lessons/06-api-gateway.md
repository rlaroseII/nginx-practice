---
title: An API gateway
section: Reverse proxy
learn: routing by path, JSON errors, API keys with map, rate limits per key
lab: clean
---
# An API gateway

One front door for several APIs: lb routes each path to its service,
answers unknown ones in JSON, asks for a key, and limits each key.

```setup
set -e
firewall-cmd -q --permanent --add-service=http
firewall-cmd -q --reload
setsebool -P httpd_can_network_connect on
systemctl enable -q --now nginx
```

> An API gateway is a reverse proxy that routes by path (and method,
> header), answers errors in the API's format, checks who is calling, and
> limits each caller. In NGINX: locations, `upstream`s, `map`, `return`,
> `limit_req`. `proxy_pass http://host:port;` with no URI passes the path
> as it came; `proxy_pass http://host:port/x/;` replaces the matched
> location's prefix with `/x/`.

## Routes
For `api.lab.example`: `/api/v1/orders/` goes to `app:8081`, `/api/v1/users/` to `app:8082`, and `/api/v2/` to an upstream `api_v2` of `app:8083` and `app:8084`. The backends' `/api/...` answer JSON naming the app and the path.

```hint
A location per route, each with its own `proxy_pass`; the third proxies to an `upstream` block. With no URI in proxy_pass, the path passes as it is.
```

```check host=app
# why: the three routes do not reach app1, app2 and the api_v2 pool as asked
o=$(curl -s --max-time 5 -H 'Host: api.lab.example' http://lb/api/v1/orders/7)
u=$(curl -s --max-time 5 -H 'Host: api.lab.example' http://lb/api/v1/users/3)
v=$(curl -s --max-time 5 -H 'Host: api.lab.example' http://lb/api/v2/x)
[ "$o" = '{"app": "app1", "path": "/api/v1/orders/7"}' ] &&
[ "$u" = '{"app": "app2", "path": "/api/v1/users/3"}' ] &&
printf '%s' "$v" | grep -Eq '^\{"app": "app[34]", "path": "/api/v2/x"\}$'
```

```solution
cat > /etc/nginx/conf.d/api.conf <<'X'
upstream api_v2 {
    server app:8083;
    server app:8084;
}
server {
    listen 80;
    server_name api.lab.example;

    location /api/v1/orders/ {
        proxy_pass http://app:8081;
    }
    location /api/v1/users/ {
        proxy_pass http://app:8082;
    }
    location /api/v2/ {
        proxy_pass http://api_v2;
    }
}
X
nginx -t -q && systemctl reload nginx
```

## Unknown APIs, in JSON
Any other path under `/api/` gets `404` with the body `{"error":"no such API"}` and the type `application/json`.

> `default_type application/json;` sets the type of what `return`
> sends. Single quotes around the body keep the double quotes in it.

```hint
A location for the rest of `/api/` that returns 404 itself; `default_type` sets the Content-Type of what `return` sends.
```

```check host=app
# why: another /api/ path does not get 404 with the JSON error and application/json
r=$(curl -s -D /tmp/h.$$ --max-time 5 -H 'Host: api.lab.example' -w ' %{http_code}' http://lb/api/v9/x)
t=$(grep -i '^content-type:' /tmp/h.$$ | tr -d '\r')
rm -f /tmp/h.$$
printf '%s' "$r" | grep -q '^{"error":"no such API"}' && [ "${r##* }" = 404 ] &&
printf '%s' "$t" | grep -qi 'application/json'
```

```solution
sed -i 's|^    location /api/v2/ {|    location /api/ {\n        default_type application/json;\n        return 404 '"'"'{"error":"no such API"}\\n'"'"';\n    }\n    location /api/v2/ {|' /etc/nginx/conf.d/api.conf
nginx -t -q && systemctl reload nginx
```

## A key, or no entry
Every request to `api.lab.example` needs the header `X-API-Key`: none gets `401` (`{"error":"API key needed"}`), the keys `key-alpha` and `key-beta` get through, any other key gets `403` (`{"error":"unknown key"}`).

> A `map` in http turns the key into a name, or "" for unknown keys:
> `map $http_x_api_key $api_client { default ""; key-alpha alpha;
> key-beta beta; }`. Then in the server: `if ($http_x_api_key = "") {
> return 401 ...; }` and `if ($api_client = "") { return 403 ...; }`.
> `if` with only `return` inside is safe; other uses of `if` in a
> location have surprises ("if is evil").

```hint
A `map` (in http) turns the key header ($http_x_api_key) into a client name, or empty. In the server, `if` on that variable can return 401 or 403.
```

```check host=app
# why: no key, a wrong key and the two right keys do not get 401, 403 and 200
c() { curl -s -o /dev/null -w '%{http_code}' --max-time 5 -H 'Host: api.lab.example' "$@" http://lb/api/v1/orders/1; }
[ "$(c)" = 401 ] && [ "$(c -H 'X-API-Key: nope')" = 403 ] &&
[ "$(c -H 'X-API-Key: key-alpha')" = 200 ] && [ "$(c -H 'X-API-Key: key-beta')" = 200 ]
```

```solution
sed -i '1i map $http_x_api_key $api_client {\n    default "";\n    key-alpha alpha;\n    key-beta beta;\n}\n' /etc/nginx/conf.d/api.conf
sed -i 's|^    server_name api.lab.example;|    server_name api.lab.example;\n    default_type application/json;\n\n    if ($http_x_api_key = "") {\n        return 401 '"'"'{"error":"API key needed"}\\n'"'"';\n    }\n    if ($api_client = "") {\n        return 403 '"'"'{"error":"unknown key"}\\n'"'"';\n    }|' /etc/nginx/conf.d/api.conf
nginx -t -q && systemctl reload nginx
```

## A limit per key
Each key may make 2 requests a second (a burst of 2, `nodelay`), refused with `429` beyond that. One key using up its share does not slow the other.

> The zone's key is `$api_client`: one bucket per client name. An empty
> key is not counted at all, which is fine here: those requests are
> refused earlier.

```hint
`limit_req_zone` keys its counters on any variable: use the one your map made, so each key has its own share.
```

```check host=app
# why: key-alpha is not limited to 200s then 429s, or key-beta is slowed by it
c() { curl -s -o /dev/null -w '%{http_code}\n' --max-time 5 -H 'Host: api.lab.example' -H "X-API-Key: $1" http://lb/api/v1/orders/1; }
a=$(for i in $(seq 10); do c key-alpha; done | sort -u | tr '\n' ' ')
b=$(c key-beta)
[ "$a" = '200 429 ' ] && [ "$b" = 200 ]
```

```solution
sed -i '1i limit_req_zone $api_client zone=perkey:10m rate=2r/s;\n' /etc/nginx/conf.d/api.conf
sed -i 's|^    default_type application/json;$|    default_type application/json;\n    limit_req zone=perkey burst=2 nodelay;\n    limit_req_status 429;|' /etc/nginx/conf.d/api.conf
nginx -t -q && systemctl reload nginx
```
