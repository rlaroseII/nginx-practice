---
title: TLS that does not work
section: Troubleshooting
learn: a key that does not match, an expired certificate, a wrong name, openssl to diagnose
lab: clean
---
# TLS that does not work

lb starts this lesson with three HTTPS sites, certificates from the lab's
own CA (`/etc/pki/nginx/lab-ca.crt`, its key in `private/`), and NGINX not
running. Fix each so a client that trusts the lab CA accepts it.

```setup
set -e
firewall-cmd -q --permanent --add-service=https
firewall-cmd -q --reload
P=/etc/pki/nginx
mkdir -p $P/private /root/ca
cd /root/ca
openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=Lab CA" \
    -keyout $P/private/lab-ca.key -out $P/lab-ca.crt 2>/dev/null
touch index.txt
echo 1000 > serial
printf '[ca]\ndefault_ca=d\n[d]\ndir=.\ndatabase=./index.txt\nnew_certs_dir=.\nserial=./serial\ndefault_md=sha256\npolicy=p\ncopy_extensions=copy\n[p]\ncommonName=supplied\n' > ca.cnf
issue() {   # name, the name it is really for, start, end
    openssl req -newkey rsa:2048 -nodes -subj "/CN=$2" -addext "subjectAltName=DNS:$2" \
        -keyout $P/private/$1.key -out $1.csr 2>/dev/null
    openssl ca -batch -config ca.cnf -cert $P/lab-ca.crt -keyfile $P/private/lab-ca.key \
        -startdate "$3" -enddate "$4" -in $1.csr -out $P/$1.crt -notext 2>/dev/null
}
issue secure secure.lab.example 20250101000000Z 20351231000000Z
issue old old.lab.example 20200101000000Z 20210101000000Z
issue named wrong.lab.example 20250101000000Z 20351231000000Z
# secure's key, replaced by another: they no longer match
openssl genrsa -out $P/private/secure.key 2048 2>/dev/null
chmod 600 $P/private/*.key
for s in secure old named; do
    printf 'server {\n    listen 443 ssl;\n    server_name %s.lab.example;\n    ssl_certificate %s/%s.crt;\n    ssl_certificate_key %s/private/%s.key;\n    default_type text/plain;\n    return 200 "%s ok\\n";\n}\n' \
        "$s" "$P" "$s" "$P" "$s" "$s" > /etc/nginx/conf.d/$s.conf
done
systemctl enable -q nginx
systemctl restart nginx 2>/dev/null || true
```

> Tools: `nginx -t` (it loads keys and certificates: a mismatch fails
> here), `openssl x509 -in CRT -noout -subject -issuer -dates -ext
> subjectAltName`, `openssl s_client -connect HOST:443 -servername NAME`
> (what the server really sends, and why the client refuses it:
> "certificate has expired", "Hostname mismatch"), and the error log.
> Clients check the name against subjectAltName, not the CN.
>
> A key and certificate match when their public keys are the same:
> `openssl x509 -in CRT -noout -pubkey` and `openssl pkey -in KEY -pubout`.

## It does not start
`nginx -t` fails: secure's key does not match its certificate. Issue secure a new certificate (with its current key) from the lab CA, for `secure.lab.example` (as subjectAltName too), and start NGINX.

> Sign with the CA: make a request with `openssl req -new -key
> private/secure.key -subj /CN=secure.lab.example -addext
> subjectAltName=DNS:secure.lab.example -out secure.csr`, then `openssl
> x509 -req -in secure.csr -CA lab-ca.crt -CAkey private/lab-ca.key
> -copy_extensions copy -days 365 -out secure.crt`.

```hint
`openssl x509 -noout -pubkey` and `openssl pkey -pubout` show whether a key and a certificate belong together. A new request from the current key, signed by the CA.
```

```check
# why: secure.lab.example does not answer secure ok to a client trusting the lab CA
curl -s --max-time 5 --cacert /etc/pki/nginx/lab-ca.crt --resolve secure.lab.example:443:127.0.0.1 https://secure.lab.example/ | grep -qx 'secure ok'
```

```solution
cd /etc/pki/nginx
openssl req -new -key private/secure.key -subj /CN=secure.lab.example \
    -addext subjectAltName=DNS:secure.lab.example -out /root/ca/secure2.csr 2>/dev/null
openssl x509 -req -in /root/ca/secure2.csr -CA lab-ca.crt -CAkey private/lab-ca.key \
    -CAcreateserial -copy_extensions copy -days 365 -out secure.crt 2>/dev/null
systemctl restart nginx
```

## Expired
`old.lab.example`'s certificate ran out years ago. Give it a new one from the lab CA, and reload.

```hint
`openssl x509 -noout -dates` shows it. A new request from its key, signed by the CA with new dates.
```

```check
# why: old.lab.example's certificate is still refused by a client trusting the lab CA
curl -s --max-time 5 --cacert /etc/pki/nginx/lab-ca.crt --resolve old.lab.example:443:127.0.0.1 https://old.lab.example/ | grep -qx 'old ok'
```

```solution
cd /etc/pki/nginx
openssl req -new -key private/old.key -subj /CN=old.lab.example \
    -addext subjectAltName=DNS:old.lab.example -out /root/ca/old2.csr 2>/dev/null
openssl x509 -req -in /root/ca/old2.csr -CA lab-ca.crt -CAkey private/lab-ca.key \
    -CAcreateserial -copy_extensions copy -days 365 -out old.crt 2>/dev/null
systemctl reload nginx
```

## The wrong name
`named.lab.example` serves a certificate for another name. Fix it, and reload.

```hint
`openssl x509 -noout -subject -ext subjectAltName` shows the name it has. Clients check subjectAltName, not only the CN.
```

```check
# why: named.lab.example's certificate is still for the wrong name
curl -s --max-time 5 --cacert /etc/pki/nginx/lab-ca.crt --resolve named.lab.example:443:127.0.0.1 https://named.lab.example/ | grep -qx 'named ok'
```

```solution
cd /etc/pki/nginx
openssl req -new -key private/named.key -subj /CN=named.lab.example \
    -addext subjectAltName=DNS:named.lab.example -out /root/ca/named2.csr 2>/dev/null
openssl x509 -req -in /root/ca/named2.csr -CA lab-ca.crt -CAkey private/lab-ca.key \
    -CAcreateserial -copy_extensions copy -days 365 -out named.crt 2>/dev/null
systemctl reload nginx
```
