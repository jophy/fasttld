# -*- coding: utf-8 -*-
import unittest

from fasttld import FastTLDExtract

all_suffix = FastTLDExtract(exclude_private_suffix=False)
no_private_suffix = FastTLDExtract(exclude_private_suffix=True)


class FastTLDExtractCase(unittest.TestCase):
    def test_all_suffix_trie(self):
        trie = all_suffix.trie
        self.assertEqual(trie["cn"]["com"], True)
        self.assertEqual("blogspot" in trie["uk"]["co"], True)
        self.assertEqual("*" in trie["uk"], False)
        self.assertEqual("_END" in trie["cn"], True)
        self.assertEqual(trie["ck"]["*"], True)
        self.assertEqual(trie["ck"]["!www"], True)
        self.assertEqual(trie["ir"]["xn--mgba3a4f16a"], True)
        # private domain test
        self.assertEqual(trie["com"]["appspot"], True)
        self.assertEqual(trie["ee"]["com"]["blogspot"], True)
        self.assertEqual(trie["com"]["0emm"]["*"], True)

    def test_idn_suffix_trie(self):
        trie = all_suffix.trie
        self.assertEqual(trie["香港"]["公司"], True)
        self.assertEqual(trie["新加坡"], True)

    def test_no_private_domain_trie(self):
        trie = no_private_suffix.trie
        self.assertEqual(trie["cn"]["com"], True)
        self.assertEqual(trie["uk"]["co"], True)
        # private domain test
        self.assertEqual(trie["com"], True)  # *.0emm.com or the domains like hk.com, cn.com ,etc.
        self.assertEqual("no-ip.biz" in trie, False)
        self.assertEqual("github" in trie["io"], False)

    def test_no_private_suffix_extract(self):
        self.assertEqual(
            no_private_suffix.extract("www.myownblog.blogspot.ca"),
            ("", "", "www.myownblog", "blogspot", "ca", "", "", "blogspot.ca"),
        )
        self.assertEqual(
            no_private_suffix.extract("192.168.1.1.no-ip.co.uk"),
            ("", "", "192.168.1.1", "no-ip", "co.uk", "", "", "no-ip.co.uk"),
        )

    def test_private_suffix_extract(self):
        self.assertEqual(
            all_suffix.extract("www.myownblog.blogspot.ca"),
            ("", "", "www", "myownblog", "blogspot.ca", "", "", "myownblog.blogspot.ca"),
        )
        self.assertEqual(
            all_suffix.extract("192.168.1.1.no-ip.co.uk"),
            ("", "", "192.168.1", "1", "no-ip.co.uk", "", "", "1.no-ip.co.uk"),
        )

    def test_all_extract(self):
        todo = [
            "www.google.co.uk",
            "ditu.baidu.com.cn",
            "global.prod.fastly.net",
            "www.global.prod.fastly.net",
            "map.global.prod.fastly.net",
            "www.map.global.prod.fastly.net",
        ]
        assert_list = [
            ("", "", "www", "google", "co.uk", "", "", "google.co.uk"),
            ("", "", "ditu", "baidu", "com.cn", "", "", "baidu.com.cn"),
            ("", "", "", "", "global.prod.fastly.net", "", "", ""),
            ("", "", "", "www", "global.prod.fastly.net", "", "", "www.global.prod.fastly.net"),
            ("", "", "", "map", "global.prod.fastly.net", "", "", "map.global.prod.fastly.net"),
            ("", "", "www", "map", "global.prod.fastly.net", "", "", "map.global.prod.fastly.net"),
        ]

        for t, a in zip(todo, assert_list):
            self.assertEqual(all_suffix.extract(t), a)

    def test_wildcard(self):
        todo = [
            "ck",
            "www.ck",
            "news.www.ck",
            "big.news.www.ck",
            "abc.ck",
            "123.abc.ck",
            "foo.123.abc.ck",
        ]
        assert_list = [
            ("", "", "", "", "ck", "", "", ""),
            ("", "", "", "www", "ck", "", "", "www.ck"),
            ("", "", "news", "www", "ck", "", "", "www.ck"),
            ("", "", "big.news", "www", "ck", "", "", "www.ck"),
            ("", "", "", "", "abc.ck", "", "", ""),
            ("", "", "", "123", "abc.ck", "", "", "123.abc.ck"),
            ("", "", "foo", "123", "abc.ck", "", "", "123.abc.ck"),
        ]

        for t, a in zip(todo, assert_list):
            self.assertEqual(all_suffix.extract(t), a)

    def test_not_tld(self):
        self.assertEqual(all_suffix.extract("www.abc.noexists"), ("", "", "", "", "", "", "", ""))
        self.assertEqual(no_private_suffix.extract("www.abc.noexists"),
                         ("", "", "", "", "", "", "", ""))

    def test_only_dot_tld(self):
        self.assertEqual(all_suffix.extract(".com"), ("", "", "", "", "com", "", "", ""))
        self.assertEqual(no_private_suffix.extract(".com"), ("", "", "", "", "com", "", "", ""))

    def test_one_rule(self):
        self.assertEqual(all_suffix.extract("domain.biz"),
                         ("", "", "", "domain", "biz", "", "", "domain.biz"))
        self.assertEqual(
            no_private_suffix.extract("domain.biz"),
            ("", "", "", "domain", "biz", "", "", "domain.biz")
        )

    def test_only_one_wildcard(self):
        self.assertEqual(all_suffix.extract("mm"), ("", "", "", "", "mm", "", "", ""))
        self.assertEqual(all_suffix.extract("c.mm"), ("", "", "", "", "c.mm", "", "", ""))
        self.assertEqual(all_suffix.extract("b.c.mm"), ("", "", "", "b", "c.mm", "", "", "b.c.mm"))

        self.assertEqual(no_private_suffix.extract("mm"), ("", "", "", "", "mm", "", "", ""))
        self.assertEqual(no_private_suffix.extract("c.mm"), ("", "", "", "", "c.mm", "", "", ""))
        self.assertEqual(no_private_suffix.extract("b.c.mm"),
                         ("", "", "", "b", "c.mm", "", "", "b.c.mm"))

    def test_us_k12(self):
        # k12.ak.us is a public TLD
        self.assertEqual(all_suffix.extract("ak.us"), ("", "", "", "", "ak.us", "", "", ""))
        self.assertEqual(
            all_suffix.extract("test.k12.ak.us"),
            ("", "", "", "test", "k12.ak.us", "", "", "test.k12.ak.us")
        )
        self.assertEqual(
            all_suffix.extract("www.test.k12.ak.us"),
            ("", "", "www", "test", "k12.ak.us", "", "", "test.k12.ak.us")
        )

        self.assertEqual(no_private_suffix.extract("ak.us"),
                         ("", "", "", "", "ak.us", "", "", ""))
        self.assertEqual(
            no_private_suffix.extract("test.k12.ak.us"),
                                     ("", "", "", "test", "k12.ak.us", "", "", "test.k12.ak.us")
        )
        self.assertEqual(
            no_private_suffix.extract("www.test.k12.ak.us"),
            ("", "", "www", "test", "k12.ak.us", "", "", "test.k12.ak.us"),
        )

    def test_idn(self):
        self.assertEqual(all_suffix.extract("食狮.com.cn"),
                         ("", "", "", "食狮", "com.cn", "", "", "食狮.com.cn"))

        self.assertEqual(no_private_suffix.extract("食狮.com.cn"),
                         ("", "", "", "食狮", "com.cn", "", "", "食狮.com.cn"))

    def test_punycode(self):
        self.assertEqual(
            all_suffix.extract("xn--85x722f.com.cn"),
            ("", "", "", "xn--85x722f", "com.cn", "", "", "xn--85x722f.com.cn"),
        )

        self.assertEqual(
            no_private_suffix.extract("xn--85x722f.com.cn"),
            ("", "", "", "xn--85x722f", "com.cn", "", "", "xn--85x722f.com.cn"),
        )

    def test_scheme_port_path(self):
        # no_private_suffix
        no_private_suffix_asserts = [
            ("https://", "", "", "blogspot", "com", "", "", "blogspot.com"),
            ("https://", "", "google", "blogspot", "com", "", "", "blogspot.com"),
            ("https://", "", "google", "blogspot", "com", "8080", "", "blogspot.com"),
            ("ftp://", "", "google", "blogspot", "com", "8080",
             "a/long/path?query=42things", "blogspot.com"),
            ("ftp://", "", "", "blogspot", "com", "8080",
             "a/long/path?query=42things", "blogspot.com"),
            ("https://", "", "", "blogspot", "com", "8080", "", "blogspot.com"),
        ]
        self.assertEqual(
            no_private_suffix.extract("https://blogspot.com"), no_private_suffix_asserts[0]
        )
        self.assertEqual(
            no_private_suffix.extract("https://blogspot.com", subdomain=False),
            no_private_suffix_asserts[0],
        )

        self.assertEqual(
            no_private_suffix.extract("https://google.blogspot.com"), no_private_suffix_asserts[1]
        )
        self.assertEqual(
            no_private_suffix.extract("https://google.blogspot.com", subdomain=False),
            no_private_suffix_asserts[0],
        )
        self.assertEqual(
            no_private_suffix.extract("https://google.blogspot.com:8080"),
            no_private_suffix_asserts[2],
        )
        self.assertEqual(
            no_private_suffix.extract("https://google.blogspot.com:8080", subdomain=False),
            no_private_suffix_asserts[5],
        )
        self.assertEqual(
            no_private_suffix.extract(
                "ftp://google.blogspot.com:8080/a/long/path?query=42things"
            ),
            no_private_suffix_asserts[3],
        )
        self.assertEqual(
            no_private_suffix.extract(
                "ftp://google.blogspot.com:8080/a/long/path?query=42things", subdomain=False
            ),
            no_private_suffix_asserts[4],
        )

        # all_suffix
        all_suffix_asserts = [
            ("https://", "", "abc", "google", "blogspot.com", "", "", "google.blogspot.com"),
            ("https://", "", "", "google", "blogspot.com", "", "", "google.blogspot.com"),
            ("ftp://", "", "abc", "google", "blogspot.com", "8080",
             "a/long/path?query=42things", "google.blogspot.com"),
            ("ftp://", "", "", "google", "blogspot.com", "8080",
             "a/long/path?query=42things", "google.blogspot.com"),
            ("https://", "", "abc", "google", "blogspot.com", "8080",
             "", "google.blogspot.com"),
            ("https://", "", "", "google", "blogspot.com", "8080",
             "", "google.blogspot.com"),
        ]
        self.assertEqual(
            all_suffix.extract("https://abc.google.blogspot.com"), all_suffix_asserts[0]
        )
        self.assertEqual(
            all_suffix.extract("https://abc.google.blogspot.com", subdomain=False),
            all_suffix_asserts[1],
        )

        self.assertEqual(
            all_suffix.extract("https://abc.google.blogspot.com"), all_suffix_asserts[0]
        )
        self.assertEqual(
            all_suffix.extract("https://abc.google.blogspot.com", subdomain=False),
            all_suffix_asserts[1],
        )
        self.assertEqual(
            all_suffix.extract("https://abc.google.blogspot.com:8080"), all_suffix_asserts[4]
        )
        self.assertEqual(
            all_suffix.extract("https://abc.google.blogspot.com:8080", subdomain=False),
            all_suffix_asserts[5],
        )
        self.assertEqual(
            all_suffix.extract("ftp://abc.google.blogspot.com:8080" "/a/long/path?query=42things"),
            all_suffix_asserts[2],
        )
        self.assertEqual(
            all_suffix.extract(
                "ftp://abc.google.blogspot.com:8080" "/a/long/path?query=42things", subdomain=False
            ),
            all_suffix_asserts[3],
        )

    def test_random_text(self):
        self.assertEqual(all_suffix.extract("this is a text without a domain"), ("", "", "", "", "", "", "", ""))
        self.assertEqual(all_suffix.extract("Null byte\x00string"), ("", "", "", "", "", "", "", ""))

    def test_userinfo(self):
        self.assertEqual(
            all_suffix.extract("user@example.com"),
            ("", "user", "", "example", "com", "", "", "example.com"),
        )
        self.assertEqual(
            all_suffix.extract("https://user:pw@www.example.co.uk:8080/a/b"),
            ("https://", "user:pw", "www", "example", "co.uk", "8080", "a/b", "example.co.uk"),
        )
        # "@" after the host is not a userinfo delimiter
        self.assertEqual(
            all_suffix.extract("https://example.com/a@b"),
            ("https://", "", "", "example", "com", "", "a@b", "example.com"),
        )
        self.assertEqual(
            all_suffix.extract("example.com:80/a@b"),
            ("", "", "", "example", "com", "80", "a@b", "example.com"),
        )
        self.assertEqual(
            all_suffix.extract("example.com?mail=a@b.org"),
            ("", "", "", "example", "com", "", "", "example.com"),
        )
        self.assertEqual(
            all_suffix.extract("example.com#a@b.org"),
            ("", "", "", "example", "com", "", "", "example.com"),
        )
        # the last "@" of the authority is the delimiter
        self.assertEqual(
            all_suffix.extract("https://user:p@ss@example.com/a@b"),
            ("https://", "user:p@ss", "", "example", "com", "", "a@b", "example.com"),
        )

    def test_ip(self):
        self.assertEqual(
            all_suffix.extract("1.1.1.1"), ("", "", "", "1.1.1.1", "", "", "", "1.1.1.1")
        )
        self.assertEqual(
            all_suffix.extract("255.255.255.255."),
            ("", "", "", "255.255.255.255", "", "", "", "255.255.255.255"),
        )
        # scheme, userinfo, port and path of an IP address are kept
        self.assertEqual(
            all_suffix.extract("https://192.168.1.1"),
            ("https://", "", "", "192.168.1.1", "", "", "", "192.168.1.1"),
        )
        self.assertEqual(
            all_suffix.extract("ftp://user@192.168.1.1:8080/a/b?c=1", subdomain=False),
            ("ftp://", "user", "", "192.168.1.1", "", "8080", "a/b?c=1", "192.168.1.1"),
        )
        # only strict dotted-decimal IPv4 addresses are IP addresses
        for not_ip in [
            "1",
            "0",
            "12345",
            "1.2.3",
            "127.1",
            "256.1.1.1",
            "01.1.1.1",
            "1.2.3.4.5",
            "0x7f.0.0.1",
            "0x7f000001",
            "1.2.3.4 garbage",
        ]:
            self.assertEqual(all_suffix.extract(not_ip), ("", "", "", "", "", "", "", ""))
        # an IP address followed by a suffix is a domain name
        self.assertEqual(
            no_private_suffix.extract("192.168.1.1.no-ip.co.uk"),
            ("", "", "192.168.1.1", "no-ip", "co.uk", "", "", "no-ip.co.uk"),
        )
        self.assertEqual(
            all_suffix.extract("4.3.2.1.in-addr.arpa"),
            ("", "", "4.3.2", "1", "in-addr.arpa", "", "", "1.in-addr.arpa"),
        )

    def test_case_insensitive(self):
        expected = ("", "", "www", "google", "com", "", "", "google.com")
        for url in ["www.google.com", "WWW.GOOGLE.COM", "wWw.GoOgLe.cOm", "Www.Google.Com."]:
            self.assertEqual(all_suffix.extract(url), expected)
            self.assertEqual(no_private_suffix.extract(url), expected)
        self.assertEqual(
            all_suffix.extract("WWW.MyOwnBlog.BLOGSPOT.CA"),
            ("", "", "www", "myownblog", "blogspot.ca", "", "", "myownblog.blogspot.ca"),
        )
        self.assertEqual(
            all_suffix.extract("News.WWW.CK"), ("", "", "news", "www", "ck", "", "", "www.ck")
        )
        # only the host is lowered
        self.assertEqual(
            all_suffix.extract("HTTPS://User:PW@WWW.Example.CO.UK:8080/Path?Q=A"),
            ("HTTPS://", "User:PW", "www", "example", "co.uk", "8080", "Path?Q=A",
             "example.co.uk"),
        )
        self.assertEqual(
            all_suffix.extract("WWW.Google.COM", subdomain=False),
            ("", "", "", "google", "com", "", "", "google.com"),
        )

    def test_dirty_input(self):
        empty = ("", "", "", "", "", "", "", "")
        todo = [
            ("www.google.com.", ("", "", "www", "google", "com", "", "", "google.com")),
            (" \t\ufeffwww.google.com \r\n", ("", "", "www", "google", "com", "", "", "google.com")),
            ("_dmarc.example.com", ("", "", "_dmarc", "example", "com", "", "", "example.com")),
            ("_sip._tcp.example.co.uk",
             ("", "", "_sip._tcp", "example", "co.uk", "", "", "example.co.uk")),
            ("*.example.com", ("", "", "*", "example", "com", "", "", "example.com")),
            ("a..b.com", ("", "", "a.", "b", "com", "", "", "b.com")),
            ("exa mple.com", ("", "", "", "exa mple", "com", "", "", "exa mple.com")),
            ("exam\x00ple.com", ("", "", "", "exam\x00ple", "com", "", "", "exam\x00ple.com")),
            ("example.com:notaport", ("", "", "", "example", "com", "", "", "example.com")),
            ("example.com:" + "9" * 5000, ("", "", "", "example", "com", "", "", "example.com")),
            ("", empty),
            (" ", empty),
            (".", empty),
            ("...", empty),
            ("localhost", empty),
            ("wpad", empty),
            ("\x00", empty),
            ("\udcff", empty),
            ("::1", empty),
            ("[2001:db8::1]:53", empty),
            ("A" * 100000, empty),
        ]
        for t, a in todo:
            self.assertEqual(all_suffix.extract(t), a)

        long_label = "x" * 300
        self.assertEqual(
            all_suffix.extract("www." + long_label + ".com"),
            ("", "", "www", long_label, "com", "", "", long_label + ".com"),
        )
        many_labels = ".".join(["a"] * 2000)
        self.assertEqual(
            all_suffix.extract(many_labels + ".example.com"),
            ("", "", many_labels, "example", "com", "", "", "example.com"),
        )

    def test_nested_dict(self):
        d = {}
        all_suffix.nested_dict(d, keys=["ac"])
        all_suffix.nested_dict(d, keys=["ac", "com"])
        all_suffix.nested_dict(d, keys=["ac", "edu"])
        all_suffix.nested_dict(d, keys=["ac", "gov"])
        all_suffix.nested_dict(d, keys=["ac", "net"])
        all_suffix.nested_dict(d, keys=["ac", "mil"])
        all_suffix.nested_dict(d, keys=["ac", "org"])

        all_suffix.nested_dict(d, keys=["ck", "*"])
        all_suffix.nested_dict(d, keys=["ck", "!www"])
        self.assertDictEqual(
            d,
            {
                "ac": {
                    "_END": True,
                    "com": True,
                    "edu": True,
                    "gov": True,
                    "net": True,
                    "mil": True,
                    "org": True,
                },
                "ck": {"*": True, "!www": True},
            },
        )


if __name__ == "__main__":
    unittest.main()
