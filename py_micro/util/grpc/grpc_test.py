
import unittest

from .grpc import service_method

class TestGrpc(unittest.TestCase):
    def test_service_method(self):
        test_cases = [
            {"input": "Foo.Bar", "service": "Foo", "method": "Bar", "err": False},
            {"input": "/Foo/Bar", "service": "Foo", "method": "Bar", "err": False},
            {"input": "/package.Foo/Bar", "service": "Foo", "method": "Bar", "err": False},
            {"input": "/a.package.Foo/Bar", "service": "Foo", "method": "Bar", "err": False},
            {"input": "a.package.Foo/Bar", "service": "", "method": "", "err": True},
            {"input": "/Foo/Bar/Baz", "service": "", "method": "", "err": True},
            {"input": "Foo.Bar.Baz", "service": "", "method": "", "err": True},
        ]
        for test in test_cases:
            if test["err"]:
                with self.assertRaises(ValueError):
                    service_method(test["input"])
            else:
                service, method = service_method(test["input"])
                self.assertEqual(service, test["service"])
                self.assertEqual(method, test["method"])


