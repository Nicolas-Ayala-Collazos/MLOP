import json
import unittest
from unittest.mock import Mock

from scripts.verificar_tag_lab import RegistryError, require_new_tag, validate_version


def body(value):
    return json.dumps(value).encode()


UNKNOWN = body({"errors": [{"code": "MANIFEST_UNKNOWN"}]})
TOKEN = (200, body({"token": "test-token"}))
FOUND = (200, b"{}")


class TestPublicacionLab(unittest.TestCase):
    def test_absent_only_with_visible_baseline(self):
        request = Mock(side_effect=[TOKEN, FOUND, (404, UNKNOWN)])
        require_new_tag("0.1.1", request)
        self.assertEqual(request.call_count, 3)
        self.assertTrue(request.call_args_list[1].args[0].endswith("/0.1.0"))
        self.assertTrue(request.call_args_list[2].args[0].endswith("/0.1.1"))

    def test_rejects_existing_tag(self):
        with self.assertRaisesRegex(RegistryError, "already exists"):
            require_new_tag("0.1.1", Mock(side_effect=[TOKEN, FOUND, FOUND]))

    def test_baseline_unavailable(self):
        request = Mock(side_effect=[TOKEN, (404, UNKNOWN)])
        with self.assertRaisesRegex(RegistryError, "baseline"):
            require_new_tag("0.1.1", request)
        self.assertEqual(request.call_count, 2)

    def test_inconclusive_responses(self):
        for response in [(401, b""), (403, b""), (429, b""), (500, b""),
                         (302, b""), (404, b"not json"),
                         (404, body({"errors": [{"code": "NAME_UNKNOWN"}]})),
                         (404, body({"errors": [{"code": "MANIFEST_UNKNOWN"}, {"code": "DENIED"}]}))]:
            with self.subTest(response=response):
                with self.assertRaises(RegistryError):
                    require_new_tag("0.1.1", Mock(side_effect=[TOKEN, FOUND, response]))

    def test_transport_failure_stops(self):
        with self.assertRaises(RegistryError):
            require_new_tag("0.1.1", Mock(side_effect=[TOKEN, FOUND, RegistryError("offline")]))

    def test_bad_token_stops(self):
        for response in [(401, b""), (200, b"bad"), (200, body({"token": ""}))]:
            with self.subTest(response=response):
                with self.assertRaises(RegistryError):
                    require_new_tag("0.1.1", Mock(return_value=response))

    def test_invalid_or_reserved_version_never_queries(self):
        for version in ["", "latest", "0.1.0", "01.2.3", "v1.2.3", "1.2.3-rc", "1.2.3\n", "1.2.3; echo x", "1/2/3"]:
            with self.subTest(version=version):
                request = Mock()
                with self.assertRaises(RegistryError):
                    require_new_tag(version, request)
                request.assert_not_called()
        validate_version("1.2.3")
