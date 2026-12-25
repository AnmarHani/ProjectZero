---
title: Change the address or HTTPS
words: domain, address, url, https, tls, ssl, certificate, expired, secure, own domain
page: /{workspace}/settings/server
permission: org.settings.manage
---

The address and its certificate are set on the server. A wrong address in the settings would lock everybody out.

1. Open **Settings**, then **Server**, and go to **Address and HTTPS**. It shows the address, who takes care of HTTPS, and how long the certificate is valid.
2. Copy the command that is shown there.
3. Run it on the server, in the folder of the app. It asks for the new address and checks it.

A warning appears here fourteen days before the certificate ends. If the server fetches it by itself, check that ports 80 and 443 are open.
