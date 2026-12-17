"""Secure connection (HTTPS) on the local network.

Safari only lets a page use the camera over HTTPS, and presence detection needs the camera. PadDesk creates its own
small certificate authority on this PC (tls/ca.pem, valid 10 years) and a server certificate for this PC's current
addresses (renewed automatically when they change). You install the authority on the tablet once:
  1. Open http://<PC>:8787/paddesk-ca.crt on the tablet → "Allow" → Settings → Profile Downloaded → Install.
  2. Settings → General → About → Certificate Trust Settings → turn on "PadDesk".
Then open https://<PC>:8788. The private keys never leave this PC.
"""
import datetime
import ipaddress
import os
import socket
import ssl
import threading

from .log import log
from .paths import DATA_DIR

TLS_DIR = os.path.join(DATA_DIR, "tls")


def _now():
    return datetime.datetime.now(datetime.timezone.utc)


def _key():
    from cryptography.hazmat.primitives.asymmetric import ec
    return ec.generate_private_key(ec.SECP256R1())


def _write(path, data):
    tmp = path + ".tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def ensure(ips, folder=TLS_DIR, names=(), leaf="server"):
    """Create/refresh the CA and a server certificate. Returns (cert_path, key_path, ca_path).
    names: extra addresses (public IP or your own domain) for remote access; leaf: certificate file name."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
    os.makedirs(folder, exist_ok=True)
    ca_p, cak_p = os.path.join(folder, "ca.pem"), os.path.join(folder, "ca-key.pem")
    crt_p, key_p = os.path.join(folder, leaf + ".pem"), os.path.join(folder, leaf + "-key.pem")
    ips_p = os.path.join(folder, "ips.txt" if leaf == "server" else leaf + "-ips.txt")
    pem = serialization.Encoding.PEM
    nopw = serialization.NoEncryption()
    pk8 = serialization.PrivateFormat.PKCS8
    ver_p = os.path.join(folder, "v2")
    if not os.path.exists(ver_p):                 # 3.8.0 pre-release certificates lacked key identifiers
        for p in (ca_p, cak_p):
            if os.path.exists(p):
                os.remove(p)
    if not (os.path.exists(ca_p) and os.path.exists(cak_p)):
        k = _key()
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "PadDesk (%s)" % socket.gethostname()[:40]),
                          x509.NameAttribute(NameOID.ORGANIZATION_NAME, "PadDesk")])
        ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(k.public_key())
              .serial_number(x509.random_serial_number()).not_valid_before(_now() - datetime.timedelta(days=1))
              .not_valid_after(_now() + datetime.timedelta(days=3650))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(k.public_key()), critical=False)
              .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False,
                                           key_encipherment=False, data_encipherment=False, key_agreement=False,
                                           encipher_only=False, decipher_only=False), critical=True)
              .sign(k, hashes.SHA256()))
        _write(cak_p, k.private_bytes(pem, pk8, nopw))
        _write(ca_p, ca.public_bytes(pem))
        for p in [crt_p, ips_p] + [os.path.join(folder, n) for n in ("server.pem", "ips.txt", "away.pem", "away-ips.txt")]:
            if os.path.exists(p):
                os.remove(p)
        with open(ver_p, "w") as f:
            f.write("2")
    extra_ip, dns = set(), set()
    for n in names or ():
        n = str(n).strip().strip("[]").lower()
        if not n:
            continue
        try:
            extra_ip.add(str(ipaddress.ip_address(n)))
        except ValueError:
            dns.add(n)
    want = sorted(set(ips) | {"127.0.0.1"} | extra_ip)
    dns = sorted(dns)
    stamp = ",".join(want) + ("|" + ",".join(dns) if dns else "")
    have = open(ips_p).read() if os.path.exists(ips_p) else ""
    if not os.path.exists(crt_p) or have != stamp:
        with open(ca_p, "rb") as f:
            ca = x509.load_pem_x509_certificate(f.read())
        with open(cak_p, "rb") as f:
            cak = serialization.load_pem_private_key(f.read(), None)
        k = _key()
        host = socket.gethostname()
        san = [x509.DNSName("localhost"), x509.DNSName(host[:60]), x509.DNSName("paddesk.local")] + \
              [x509.DNSName(d) for d in dns] + [x509.IPAddress(ipaddress.ip_address(i)) for i in want]
        cert = (x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "PadDesk")]))
                .issuer_name(ca.subject).public_key(k.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(_now() - datetime.timedelta(days=1)).not_valid_after(_now() + datetime.timedelta(days=800))
                .add_extension(x509.SubjectAlternativeName(san), critical=False)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .add_extension(x509.KeyUsage(digital_signature=True, key_encipherment=False, content_commitment=False,
                                             data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False,
                                             encipher_only=False, decipher_only=False), critical=True)
                .add_extension(x509.SubjectKeyIdentifier.from_public_key(k.public_key()), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(cak.public_key()), critical=False)
                .sign(cak, hashes.SHA256()))
        _write(key_p, k.private_bytes(pem, pk8, nopw))
        _write(crt_p, cert.public_bytes(pem))
        with open(ips_p, "w") as f:
            f.write(stamp)
    return crt_p, key_p, ca_p


def ca_der(folder=TLS_DIR):
    """The authority's public certificate (DER), what the tablet installs. Nothing secret."""
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    with open(os.path.join(folder, "ca.pem"), "rb") as f:
        return x509.load_pem_x509_certificate(f.read()).public_bytes(serialization.Encoding.DER)


def start(make_server, port, ips):
    """Run a second, HTTPS copy of the same server. Returns the server or None."""
    try:
        crt, key, _ = ensure(ips)
        srv = make_server(port)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(crt, key)
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True, do_handshake_on_connect=False)
        threading.Thread(target=srv.serve_forever, daemon=True, name="https").start()
        log.info("  Tablet (secure):   https://%s:%d", ips[0] if ips else "127.0.0.1", port)
        return srv
    except Exception as e:
        log.warning("[https] could not start: %s", e)
        return None
