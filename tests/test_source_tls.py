import ssl
import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock
from urllib.error import URLError

from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, pkcs7
from cryptography.x509.oid import AuthorityInformationAccessOID, NameOID

from services.api import source_fetch, source_tls

AIA = 'http://certs.example.gov.in/intermediate.crt'


def name(text):
    return x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, text)])


def certificate(subject, key, issuer_name, signer, ca, aia=None):
    now = datetime.now(timezone.utc)
    builder = (x509.CertificateBuilder().subject_name(name(subject)).issuer_name(name(issuer_name))
               .public_key(key.public_key()).serial_number(x509.random_serial_number())
               .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=30))
               .add_extension(x509.BasicConstraints(ca=ca, path_length=None), critical=True))
    if aia:
        builder = builder.add_extension(x509.AuthorityInformationAccess([x509.AccessDescription(
            AuthorityInformationAccessOID.CA_ISSUERS, x509.UniformResourceIdentifier(aia))]), critical=False)
    return builder.sign(signer, hashes.SHA256())


def chain():
    root_key, middle_key, leaf_key = (ec.generate_private_key(ec.SECP256R1()) for _ in range(3))
    root = certificate('Root', root_key, 'Root', root_key, True)
    middle = certificate('Intermediate', middle_key, 'Root', root_key, True)
    leaf = certificate('site.example.gov.in', leaf_key, 'Intermediate', middle_key, False, AIA)
    return root, middle, leaf


class Served:
    def __init__(self, data):
        self.data = data

    def open(self, request, timeout=None):
        return self

    def read(self, limit=None):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def verify_error(code):
    error = ssl.SSLCertVerificationError(1, 'certificate verify failed')
    error.verify_code = code
    return URLError(error)


class TlsTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(mock.patch.dict(source_tls._learned, clear=True))
        self.root, self.middle, self.leaf = chain()

    def issuer(self, served):
        guard = mock.Mock()
        with mock.patch.object(source_tls, 'build_opener', return_value=Served(served)):
            return source_tls._issuer_of(self.leaf, guard, 5), guard

    def test_context_keeps_verification_and_never_trusts_partial_chains(self):
        context = source_tls.context()
        self.assertEqual(context.verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(context.check_hostname)
        self.assertTrue(context.options & getattr(ssl, 'OP_LEGACY_SERVER_CONNECT', 0x4))
        self.assertFalse(context.verify_flags & getattr(ssl, 'VERIFY_X509_PARTIAL_CHAIN', 0))

    def test_only_a_missing_intermediate_triggers_a_lookup(self):
        self.assertTrue(source_tls.missing_issuer(verify_error(20)))
        self.assertFalse(source_tls.missing_issuer(verify_error(10)))  # expired: a real fault, never worked around
        self.assertFalse(source_tls.missing_issuer(URLError(TimeoutError())))

    def test_reads_the_intermediate_in_every_published_format(self):
        for data in (self.middle.public_bytes(Encoding.DER), self.middle.public_bytes(Encoding.PEM),
                     pkcs7.serialize_certificates([self.middle], Encoding.DER)):
            found, guard = self.issuer(data)
            self.assertEqual(found, self.middle)
            guard.assert_called_once_with('certs.example.gov.in')

    def test_rejects_a_root_a_stranger_or_a_non_ca_offered_as_the_issuer(self):
        stranger_key = ec.generate_private_key(ec.SECP256R1())
        impostor = certificate('Intermediate', stranger_key, 'Root', stranger_key, True)
        not_ca = certificate('Intermediate', stranger_key, 'Root', stranger_key, False)
        for offered in (self.root, impostor, not_ca):
            self.assertIsNone(self.issuer(offered.public_bytes(Encoding.DER))[0])

    def test_learned_intermediate_is_used_only_for_its_own_site(self):
        before = source_tls.context().cert_store_stats()['x509_ca']
        with mock.patch.object(source_tls, '_peer_certificate', return_value=self.leaf), \
                mock.patch.object(source_tls, 'build_opener', return_value=Served(self.middle.public_bytes(Encoding.DER))):
            self.assertEqual(source_tls.learn_issuer('www.site.example.gov.in', mock.Mock()), 1)
        self.assertEqual(source_tls.context('site.example.gov.in').cert_store_stats()['x509_ca'], before + 1)
        # Every other site is verified exactly as before: a learned certificate never widens trust elsewhere.
        self.assertEqual(source_tls.context('other.gov.in').cert_store_stats()['x509_ca'], before)

    def test_client_retries_once_after_learning_and_otherwise_reports_the_original_error(self):
        client = source_fetch.Client('https://site.example.gov.in')
        response = mock.Mock()
        client.opener = mock.Mock(**{'open.side_effect': verify_error(20)})
        with mock.patch.object(source_tls, 'learn_issuer', return_value=1), \
                mock.patch.object(client, 'build', return_value=mock.Mock(**{'open.return_value': response})):
            self.assertIs(client.open('https://site.example.gov.in/'), response)
        client.opener = mock.Mock(**{'open.side_effect': verify_error(20)})
        with mock.patch.object(source_tls, 'learn_issuer', side_effect=ValueError('private address')):
            with self.assertRaises(URLError):
                client.open('https://site.example.gov.in/')


if __name__ == '__main__':
    unittest.main()
