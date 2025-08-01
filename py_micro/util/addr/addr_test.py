
import unittest
import ipaddress
from .addr import is_local, extract, find_ip, ErrIPNotFound

class TestAddr(unittest.TestCase):
    def test_is_local(self):
        test_data = [
            {"addr": "localhost", "expect": True},
            {"addr": "localhost:8080", "expect": True},
            {"addr": "127.0.0.1", "expect": True},
            {"addr": "127.0.0.1:1001", "expect": True},
            {"addr": "80.1.1.1", "expect": False},
        ]
        for d in test_data:
            res = is_local(d["addr"])
            self.assertEqual(res, d["expect"])

    def test_extract(self):
        test_data = [
            {"addr": "127.0.0.1", "expect": "127.0.0.1", "parse": False},
            {"addr": "10.0.0.1", "expect": "10.0.1.1", "parse": False},
            {"addr": "", "expect": "", "parse": True},
            {"addr": "0.0.0.0", "expect": "", "parse": True},
            {"addr": "[::]", "expect": "", "parse": True},
        ]
        for d in test_data:
            addr = extract(d["addr"])
            if d["parse"]:
                try:
                    ipaddress.ip_address(addr)
                except ValueError:
                    self.fail("Unexpected invalid IP")
            else:
                self.assertEqual(addr, d["expect"])

    def test_find_ip(self):
        test_cases = [
            {"addrs": [], "ip": None, "err_msg": "no IP address found, and explicit IP not provided"},
            {"addrs": [{"addr": "127.0.0.1"}], "ip": "127.0.0.1"},
            {"addrs": [{"addr": "127.0.0.1"}, {"addr": "::1"}], "ip": "127.0.0.1"},
            {"addrs": [{"addr": "::1"}], "ip": "::1"},
            {"addrs": [{"addr": "10.0.0.1"}, {"addr": "127.0.0.1"}], "ip": "10.0.0.1"},
            {"addrs": [{"addr": "10.0.0.1"}, {"addr": "100.0.0.1"}, {"addr": "127.0.0.1"}], "ip": "10.0.0.1"},
            {"addrs": [{"addr": "100.0.0.1"}, {"addr": "10.0.0.1"}, {"addr": "127.0.0.1"}], "ip": "10.0.0.1"},
            {"addrs": [{"addr": "100.0.0.1"}, {"addr": "127.0.0.1"}], "ip": "100.0.0.1"},
            {"addrs": [{"addr": "100.0.0.1"}, {"addr": "::1"}], "ip": "100.0.0.1"},
            {"addrs": [{"addr": "::1"}, {"addr": "100.0.0.1"}], "ip": "100.0.0.1"},
            {"addrs": [{"addr": "::1"}, {"addr": "2001:db8:85a3::8a2e:370:7334"}, {"addr": "100.0.0.1"}], "ip": "2001:db8:85a3::8a2e:370:7334"},
            {"addrs": [{"addr": "100.0.0.1"}, {"addr": "2001:db8:85a3::8a2e:370:7334"}], "ip": "100.0.0.1"},
        ]
        for tc in test_cases:
            if tc["ip"] is None:
                with self.assertRaises(ErrIPNotFound) as cm:
                    find_ip(tc["addrs"])
                self.assertEqual(str(cm.exception), tc["err_msg"])
            else:
                ip = find_ip(tc["addrs"])
                self.assertEqual(ip, tc["ip"])

