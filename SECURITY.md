# Security policy

This preview is intended for a single user on a trusted private LAN. Do not expose it directly to the internet or use it on public/shared Wi-Fi. HTTP is unencrypted and a URL token grants access to sensitive PC actions. There is no per-device authorization, rate limiting, TLS or formal security audit. Host validation and a custom mutation header mitigate some browser-based cross-origin requests, not network interception or token theft.

The token is generated locally in `%LOCALAPPDATA%\NoirRemotePublic\token.txt`. To revoke it, stop the server, delete that file, and restart. Update your phone shortcut. Never commit the token or the generated private URL. If you suspect compromise, stop the server and rotate the token immediately.

Report vulnerabilities privately through GitHub's private vulnerability reporting feature if enabled, rather than posting exploit details or credentials in a public issue. Run without administrator privileges.
