"""HTTPS settings for public government sources, with certificate checks always on.

Many Indian government sites have one of two server faults that browsers tolerate:
- They omit the intermediate certificate. Browsers fetch it from the address published
  in the site's certificate (Authority Information Access); `learn_issuer` does the same.
- Their load balancers lack RFC 5746 secure renegotiation, which OpenSSL 3 refuses by
  default. These are read-only fetches of public pages and never renegotiate.

A fetched intermediate must have signed the certificate below it, must be a CA, and must
not be self-signed. Partial chains are rejected, so every chain still has to end at a root
in the system trust store. Learned intermediates are used only for the site that needed them,
so one site's certificate path can never change how another site is verified.
"""
import ssl
import threading
import warnings
from urllib.parse import urlsplit
from urllib.request import Request, build_opener

from cryptography import x509
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.serialization import Encoding, pkcs7
from cryptography.x509.oid import AuthorityInformationAccessOID, ExtensionOID

MAX_CERTIFICATE_BYTES = 64 * 1024
MAX_LEARNED_SITES = 500
MISSING_ISSUER = 20  # X509_V_ERR_UNABLE_TO_GET_ISSUER_CERT_LOCALLY
_lock = threading.Lock()
_learned = {}


def site(host):
    return (host or '').removeprefix('www.')


def context(host=None):
    tls = ssl.create_default_context()
    tls.options |= getattr(ssl, 'OP_LEGACY_SERVER_CONNECT', 0x4)
    tls.verify_flags &= ~getattr(ssl, 'VERIFY_X509_PARTIAL_CHAIN', 0)
    with _lock:
        learned = list(_learned.get(site(host), {}).values())
    for der in learned:
        tls.load_verify_locations(cadata=der)
    return tls


def missing_issuer(error):
    """True when verification failed only because the site did not send its intermediate."""
    reason = getattr(error, 'reason', error)
    return isinstance(reason, ssl.SSLCertVerificationError) and reason.verify_code == MISSING_ISSUER


def _peer_certificate(host, timeout):
    import socket
    probe = ssl.create_default_context()
    probe.check_hostname = False
    probe.verify_mode = ssl.CERT_NONE  # only to read the certificate; nothing is trusted from this connection
    probe.options |= getattr(ssl, 'OP_LEGACY_SERVER_CONNECT', 0x4)
    with socket.create_connection((host, 443), timeout=timeout) as raw:
        with probe.wrap_socket(raw, server_hostname=host) as tls:
            return x509.load_der_x509_certificate(tls.getpeercert(binary_form=True))


def _certificates(data):
    for loader in (x509.load_der_x509_certificate, x509.load_pem_x509_certificate):
        try:
            return [loader(data)]
        except ValueError:
            pass
    for loader in (pkcs7.load_der_pkcs7_certificates, pkcs7.load_pem_pkcs7_certificates):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter('ignore')  # many CAs publish BER-encoded bundles; the library accepts them with a warning
                return loader(data)
        except ValueError:
            pass
    return []


def _issuer_of(child, guard, timeout):
    try:
        access = child.extensions.get_extension_for_oid(ExtensionOID.AUTHORITY_INFORMATION_ACCESS).value
    except x509.ExtensionNotFound:
        return None
    for item in access:
        if item.access_method != AuthorityInformationAccessOID.CA_ISSUERS:
            continue
        url = item.access_location.value
        parts = urlsplit(url)
        if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password:
            continue
        guard(parts.hostname)
        with build_opener().open(Request(url, headers={'User-Agent': 'TenderGuru/1.0'}), timeout=timeout) as response:
            data = response.read(MAX_CERTIFICATE_BYTES + 1)
        if len(data) > MAX_CERTIFICATE_BYTES:
            continue
        for candidate in _certificates(data):
            try:
                constraints = candidate.extensions.get_extension_for_oid(ExtensionOID.BASIC_CONSTRAINTS).value
            except x509.ExtensionNotFound:
                continue
            if not constraints.ca or candidate.subject == candidate.issuer or candidate.subject != child.issuer:
                continue
            try:
                child.verify_directly_issued_by(candidate)
            except Exception:  # wrong signer or unsupported key: not this site's issuer
                continue
            return candidate
    return None


def learn_issuer(host, guard, timeout=12):
    """Fetch and remember the intermediates a site failed to send. Returns how many were learned."""
    certificate = _peer_certificate(host, timeout)
    found = {}
    for _ in range(2):
        issuer = _issuer_of(certificate, guard, timeout)
        if issuer is None:
            break
        found[issuer.fingerprint(SHA256())] = issuer.public_bytes(Encoding.DER)
        certificate = issuer
    with _lock:
        if found and (site(host) in _learned or len(_learned) < MAX_LEARNED_SITES):
            _learned.setdefault(site(host), {}).update(found)
            return len(found)
    return 0
