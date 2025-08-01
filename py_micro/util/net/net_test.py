
import unittest
import os
import socket
from .net import listen, proxy

class TestNet(unittest.TestCase):
    def test_listen(self):
        def fn(addr):
            host, port = addr.split(':')
            port = int(port) if port else 0
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind((host, port))
            s.listen(1)
            return s

        for _ in range(10):
            l = listen("localhost:10000-11000", fn)
            l.close()

    def test_proxy_env(self):
        service = "foo"
        address = ["bar"]

        s, a, ok = proxy(service, address)
        self.assertFalse(ok)

        test_cases = [
            {"key": "MICRO_PROXY", "val": "service", "expect_srv": "go.micro.proxy", "expect_addr": ""},
            {"key": "MICRO_NETWORK", "val": "service", "expect_srv": "go.micro.network", "expect_addr": ""},
            {"key": "MICRO_NETWORK_ADDRESS", "val": "10.0.0.1:8081", "expect_srv": "", "expect_addr": "10.0.0.1:8081"},
        ]
        for test in test_cases:
            os.environ[test["key"]] = test["val"]
            s, a, ok = proxy(service, address)
            self.assertTrue(ok)
            if test["expect_srv"] and s != test["expect_srv"]:
                self.fail(f"Expected service {test['expect_srv']} got {s}")
            if test["expect_addr"] and (not a or a[0] != test["expect_addr"]):
                self.fail(f"Expected address {test['expect_addr']} got {a}")
            del os.environ[test["key"]]


