# HTTPS and your domain

People sign in with passwords, so the app belongs behind HTTPS. `PZ_TLS` in `.env` says who takes care of it.

| Way     | Choose it when                                                       | What it needs                                                               |
| ------- | -------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| `auto`  | The server can be reached from the internet, and nothing is in front | A name that leads to the server, and the ports 80 and 443 open to everybody |
| `files` | You have a certificate, for example from your own company            | The certificate with its chain, and its key. You replace it before it ends  |
| `proxy` | A load balancer or another proxy is in front                         | The address of the load balancer. It takes care of the certificate          |

With `auto` and `files`, whoever comes to port 80 is sent on to HTTPS.

## Change the address or the way

The address and HTTPS are changed on the server and not in the app, because a mistake there would lock everybody out. In the folder of the server:

```sh
./projectzero domain
```

It shows the present address, asks for the new one, writes it into all settings files and starts the parts that need it. If the app does not answer afterwards, the old settings come back. The same without questions:

```sh
./projectzero domain desk.example.com --https auto --email it@example.com
./projectzero domain desk.example.com --https files
./projectzero domain desk.example.com --https proxy --balancer 10.0.0.5
```

`./projectzero domain --undo` goes back to the address before.

After a new address:

- Change it also where you have registered the app: at Google for the sign-in, and in programs that call it.
- Links in older emails lead to the old address. Let it lead to the new one for a while.

## A certificate by itself: `auto`

The proxy asks [Let's Encrypt](https://letsencrypt.org) for a certificate and renews it long before it ends. It is free, and there is nothing else to do. `CERT_EMAIL` can name an address that Let's Encrypt writes to when something is wrong.

Let's Encrypt looks at the server from the internet. If no certificate comes:

1. `getent hosts desk.example.com` must show the public address of this server.
2. The ports 80 and 443 must be open, in the firewall of the server and in that of your provider.
3. `./projectzero logs proxy` shows what Let's Encrypt said. Repair it before you try many times: after five wrong tries in an hour it makes you wait.

The certificates are in a volume of Docker, so they are still there after an update. `CERT_ACME_CA` names another certificate authority that works the same way.

## A certificate of your own: `files`

Put two files into the folder `certs`, beside `.env`:

- `fullchain.pem`: the certificate, and after it the ones that signed it
- `privkey.pem`: the key, without a password

The certificate must have the name of the app in it. `./projectzero config check` looks whether it does, whether the key belongs to it, and whether it ends soon.

To replace it, write the new files over the old ones and start the proxy again:

```sh
docker compose restart proxy
```

## A load balancer in front: `proxy`

The proxy of the app then speaks plain HTTP, on the port in `LISTEN_HTTP_PORT`. The load balancer must:

- end HTTPS and forward plain HTTP to that port
- redirect HTTP to HTTPS
- allow a response of at least ten minutes for addresses under `/api/pz/ai/`, because a small AI server writes slowly
- use `/api/pz/health/ready` as its health check: it answers 200 when the server can work, and 503 when the database, the cache or the job queue cannot be reached

Keep the port closed to everyone except the load balancer.

`TRUSTED_PROXIES` names it. Only the load balancer is believed when it says which address a visitor comes from, and wrong passwords are counted by that address. So name the load balancer alone, not the network it is in.

- Without its address, all visitors count as one, and 50 wrong passwords in 15 minutes close the sign-in for everybody.
- A load balancer on this same computer usually shows as `172.30.93.1`, the first address of `STACK_SUBNET`.
- Until December 2026 `prepare.sh` wrote all private networks there. If your `.env` still says `10.0.0.0/8 172.16.0.0/12 192.168.0.0/16`, replace it and run `docker compose up -d`.

With `auto` and `files` nobody is in front, so nobody is believed, and `TRUSTED_PROXIES` is `127.0.0.1/32`.

## Visitors with an IPv6 address

With `auto` and `files`, Docker shows visitors who come over IPv6 under its own address, so they all count as one for the limits of the sign-in. If many of your people use IPv6, let the name lead to the IPv4 address only, or put a load balancer in front.
