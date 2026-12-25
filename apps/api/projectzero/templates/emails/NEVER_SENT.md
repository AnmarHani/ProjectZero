# Plane emails without a replacement

These templates of Plane have no file here, because nothing can send them. A test and `scripts/projectzero/check_promotions.py` fail when a Plane template has neither a replacement nor a line in this list.

- `auth/magic_signin.html`: carries a sign-in code, or the code for changing one's own email address. Both are switched off in `projectzero/org/gate/disabled.py`.
- `notifications/webhook-deactivate.html`: reports a failing webhook. Webhooks are switched off there too.
