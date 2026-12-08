MNMS HTTPS certificate bundle
==============================

Files
-----
- mnms-web.crt      Server certificate for the Flask website.
- mnms-web.key      Private key used by Flask. Keep this private; do not commit it.
- mnms-web-ca.crt   Dedicated local root CA. Install this certificate as trusted
                    on each client device that should trust the MNMS website.

Covered names / addresses
-------------------------
- https://localhost:5000
- https://127.0.0.1:5000
- https://192.168.40.200:5000   (current MNMS-WIFI laptop IP)
- https://192.168.22.145:5000   (legacy laptop IP, if it is routed to this host)

Install on the MNMS Flask host
------------------------------
1. Stop Flask (Ctrl+C).
2. Back up the existing certs/mnms-web.crt and certs/mnms-web.key.
3. Copy mnms-web.crt, mnms-web.key, and mnms-web-ca.crt into the project's
   Mikrotik/certs/ directory.
4. Keep the existing certs/mnms-ca.crt unchanged. It is used for the MikroTik
   REST API TLS verification and is separate from this website CA.
5. Ensure .env uses (or leaves at the defaults):
      APP_TLS_CERT=certs/mnms-web.crt
      APP_TLS_KEY=certs/mnms-web.key
      APP_HTTPS=true
   APP_PORT can remain 5000. Restart with python run.py.

Trust on client devices
-----------------------
Install mnms-web-ca.crt as a trusted root certificate on each phone / laptop
that opens the MNMS website. Do not install mnms-web.key on client devices.

Windows: open the .crt file, Install Certificate, choose Local Machine (admin
rights required), then place it in Trusted Root Certification Authorities.

Android: Settings > Security (menu names vary) > Encryption & credentials >
Install a certificate > CA certificate. The device may require a screen lock.

After installing the CA, reopen:
    https://192.168.40.200:5000

Security notes
--------------
This is a private, locally generated CA for a private LAN / lab environment.
Trust it only on devices you control. Do not share the server private key.
The CA private key is deliberately not included in this bundle. Do not replace
certs/mnms-ca.crt; it is a different CA used for MikroTik API verification.
