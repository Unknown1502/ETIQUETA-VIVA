"""Create a DEDICATED, TEMPORARY, NAME-CONSTRAINED test CA and one server certificate for the Etiqueta Viva device-test HTTPS server.

 - The CA exists only for this test. Its private key is written OUTSIDE the repository (default: %USERPROFILE%\\.etiqueta-viva-qa-tls\\) with
   the folder's access restricted to the current Windows user. Nothing private is ever written under the repository.
 - The CA carries a critical Name Constraints extension: it can only vouch for the IP range given with --subnet and the DNS name `localhost`.
   Even if its key leaked, it could not be used to impersonate any public site.
 - The server certificate's Subject Alternative Name lists the LAN IP address (and 127.0.0.1 and localhost). Apple requires the name you
   browse to (here the IP address) to be in the SAN. Validity is short (default 7 days). RSA 2048, SHA-256.
 - Public files (CA certificate, server chain, fingerprints) go to ./public/. They are safe to share with the device owner.

Usage:  python make-test-certs.py --ip 172.20.10.12 --subnet 172.20.10.0/28            (first run: creates the CA and the server certificate)
        python make-test-certs.py --ip 172.20.10.13 --subnet 172.20.10.0/28 --reuse-ca  (new LAN address, same CA: nothing to reinstall on the phone)
It refuses to overwrite an existing CA unless --new-ca is given."""
import argparse, datetime, ipaddress, os, pathlib, subprocess, sys
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

HERE = pathlib.Path(__file__).resolve().parent
ap = argparse.ArgumentParser()
ap.add_argument("--ip", required=True, help="the PC's actual LAN IP address that the phone will browse to")
ap.add_argument("--subnet", required=True, help="CIDR the CA may vouch for, e.g. 172.20.10.0/28")
ap.add_argument("--days", type=int, default=7)
ap.add_argument("--private-dir", default=str(pathlib.Path(os.environ.get("USERPROFILE", str(pathlib.Path.home()))) / ".etiqueta-viva-qa-tls"))
ap.add_argument("--reuse-ca", action="store_true")
ap.add_argument("--new-ca", action="store_true")
a = ap.parse_args()
priv = pathlib.Path(a.private_dir).resolve()
assert HERE not in priv.parents and priv != HERE, "the private directory must be outside the repository"
for parent in priv.parents:
    assert not (parent / ".git").exists() and parent.name.lower() != "kiroween", f"refusing to place private keys under {parent}"
ip = ipaddress.ip_address(a.ip); net = ipaddress.ip_network(a.subnet, strict=False)
assert ip in net, "the server IP must be inside the CA's permitted subnet"
priv.mkdir(parents=True, exist_ok=True)
if os.name == "nt":   # restrict the folder to the current user
    subprocess.run(["icacls", str(priv), "/inheritance:r", "/grant:r", f"{os.environ['USERNAME']}:(OI)(CI)F"], check=True, capture_output=True)
ca_key_path, ca_cert_path = priv / "ev-qa-test-ca.key.pem", priv / "ev-qa-test-ca.cert.pem"
now = datetime.datetime.now(datetime.timezone.utc)
if ca_key_path.exists() and not a.new_ca:
    if not a.reuse_ca: sys.exit("A test CA already exists in the private directory. Use --reuse-ca to issue a new server certificate from it, or --new-ca to replace it (the phone would need the new CA).")
    ca_key = serialization.load_pem_private_key(ca_key_path.read_bytes(), None); ca_cert = x509.load_pem_x509_certificate(ca_cert_path.read_bytes())
    if ca_cert.not_valid_after_utc < now + datetime.timedelta(days=1): sys.exit("the existing CA is (nearly) expired; use --new-ca")
else:
    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"EV QA TEMPORARY test CA {now:%Y-%m-%d} (test only)"), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Etiqueta Viva device test")])
    ca_cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5)).not_valid_after(now + datetime.timedelta(days=a.days))
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .add_extension(x509.KeyUsage(digital_signature=False, content_commitment=False, key_encipherment=False, data_encipherment=False, key_agreement=False, key_cert_sign=True, crl_sign=True, encipher_only=False, decipher_only=False), critical=True)
        .add_extension(x509.NameConstraints(permitted_subtrees=[x509.IPAddress(net), x509.IPAddress(ipaddress.ip_network("127.0.0.1/32")), x509.DNSName("localhost")], excluded_subtrees=None), critical=True)
        .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
        .sign(ca_key, hashes.SHA256()))
    ca_key_path.write_bytes(ca_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    ca_cert_path.write_bytes(ca_cert.public_bytes(serialization.Encoding.PEM))
srv_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
srv_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, str(ip)), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Etiqueta Viva device test")])
valid_to = min(now + datetime.timedelta(days=a.days), ca_cert.not_valid_after_utc)
srv_cert = (x509.CertificateBuilder().subject_name(srv_name).issuer_name(ca_cert.subject).public_key(srv_key.public_key()).serial_number(x509.random_serial_number())
    .not_valid_before(now - datetime.timedelta(minutes=5)).not_valid_after(valid_to)
    .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
    .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False, key_encipherment=True, data_encipherment=False, key_agreement=False, key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
    .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
    .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip), x509.IPAddress(ipaddress.ip_address("127.0.0.1")), x509.DNSName("localhost")]), critical=False)
    .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
    .sign(ca_key, hashes.SHA256()))
(priv / "ev-qa-server.key.pem").write_bytes(srv_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
pub = HERE / "public"; pub.mkdir(exist_ok=True)
ca_pem = ca_cert.public_bytes(serialization.Encoding.PEM)
(pub / "ev-qa-test-ca.crt").write_bytes(ca_cert.public_bytes(serialization.Encoding.DER))     # DER .crt: what iOS and Android install from a download
(pub / "ev-qa-test-ca.pem").write_bytes(ca_pem)
(pub / "ev-qa-server-chain.pem").write_bytes(srv_cert.public_bytes(serialization.Encoding.PEM) + ca_pem)
fp = lambda c: c.fingerprint(hashes.SHA256()).hex().upper()
spki = srv_cert.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
import base64, hashlib
text = (f"Temporary Etiqueta Viva QA test CA (public certificate; the private key is NOT in the repository)\n"
        f"CA subject:            {ca_cert.subject.rfc4514_string()}\n"
        f"CA SHA-256 fingerprint: {fp(ca_cert)}\n"
        f"CA valid:              {ca_cert.not_valid_before_utc:%Y-%m-%d %H:%M} to {ca_cert.not_valid_after_utc:%Y-%m-%d %H:%M} UTC\n"
        f"CA name constraints:   IP {net}, 127.0.0.1/32 and DNS localhost only (critical)\n"
        f"Server certificate:    CN={ip}; SAN = IP {ip}, IP 127.0.0.1, DNS localhost; valid to {srv_cert.not_valid_after_utc:%Y-%m-%d %H:%M} UTC\n"
        f"Server SHA-256 fp:     {fp(srv_cert)}\n"
        f"Server SPKI SHA-256 (base64): {base64.b64encode(hashlib.sha256(spki).digest()).decode()}\n"
        f"Private keys:          {priv} (outside the repository, folder restricted to the current Windows user)\n")
(pub / "fingerprints.txt").write_text(text, encoding="utf-8")
print(text)
