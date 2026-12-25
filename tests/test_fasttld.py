import os
import random
import re
import tempfile
import time
import unittest
from unittest import mock

os.environ["FASTTLD_NO_AUTO_UPDATE"] = "1"  # the tests must not depend on the network

import fasttld  # noqa: E402
from fasttld import FastTLDExtract, TLDResult, psl  # noqa: E402

TESTS = os.path.dirname(os.path.abspath(__file__))
TEST_LIST = os.path.join(TESTS, "test.dat")
NEW_LIST = b"com\n// ===BEGIN PRIVATE DOMAINS===\nblogspot.com\n// ===END PRIVATE DOMAINS===\n"

# The tests use a small list of their own, because the bundled list changes with every update.
all_suffix = FastTLDExtract(exclude_private_suffix=False, file_path=TEST_LIST)
no_private_suffix = FastTLDExtract(exclude_private_suffix=True, file_path=TEST_LIST)


class FastTLDExtractCase(unittest.TestCase):
    def assertExtract(self, cases, extractors=(all_suffix, no_private_suffix)):
        for extractor in extractors:
            for domain, expected in cases:
                self.assertEqual(extractor.extract(domain), expected, domain)

    def test_all_suffix_trie(self):
        trie = all_suffix.trie
        self.assertEqual(trie["cn"]["com"], True)
        self.assertEqual("blogspot" in trie["uk"]["co"], True)
        self.assertEqual("*" in trie["uk"], False)
        self.assertEqual("." in trie["cn"], True)
        self.assertEqual(trie["ck"]["*"], True)
        self.assertEqual(trie["ck"]["www"], False)
        self.assertEqual(trie["ir"]["xn--mgba3a4f16a"], True)
        # private domain test
        self.assertEqual(trie["com"]["blogspot"], True)
        self.assertEqual(trie["com"]["appspot"], {".": True, "r": {"*": True}})
        self.assertEqual(trie["com"]["0emm"]["*"], True)
        self.assertEqual("." in trie["net"]["fastly"], False)

    def test_idn_suffix_trie(self):
        trie = all_suffix.trie
        self.assertEqual(trie["cn"]["公司"], True)
        self.assertEqual(trie["cn"]["xn--55qx5d"], True)
        self.assertEqual(trie["新加坡"], True)
        self.assertEqual(trie["xn--yfro4i67o"], True)

    def test_no_private_domain_trie(self):
        trie = no_private_suffix.trie
        self.assertEqual(trie["cn"]["com"], True)
        self.assertEqual(trie["uk"]["co"], True)
        # private domain test
        self.assertEqual(trie["com"], True)  # *.0emm.com or the domains like hk.com, cn.com ,etc.
        self.assertEqual(trie["io"], True)

    def test_trie_ignores_the_order_of_the_list(self):
        suffixes = psl.getPublicSuffixList(TEST_LIST)[2]
        for shuffled in (suffixes[::-1], sorted(suffixes), suffixes + suffixes):
            with tempfile.NamedTemporaryFile("w", encoding="utf-8", suffix=".dat", delete=False) as fd:
                fd.write("\n".join(shuffled))
            self.addCleanup(os.remove, fd.name)
            self.assertEqual(FastTLDExtract(file_path=fd.name).trie, all_suffix.trie)

    def test_result(self):
        result = all_suffix.extract("www.google.co.uk")
        self.assertIs(type(result), tuple)
        self.assertEqual(result, ("www", "google", "co.uk", "google.co.uk"))
        self.assertEqual(all_suffix("www.google.co.uk"), result)

    def test_namedtuple(self):
        result = all_suffix.extract("www.google.co.uk", namedtuple=True)
        self.assertIsInstance(result, TLDResult)
        self.assertEqual(result, ("www", "google", "co.uk", "google.co.uk"))
        self.assertEqual(result.subdomain, "www")
        self.assertEqual(result.domain, "google")
        self.assertEqual(result.suffix, "co.uk")
        self.assertEqual(result.domain_name, "google.co.uk")
        self.assertIsInstance(all_suffix("www.google.co.uk", namedtuple=True), TLDResult)
        # every kind of result has both forms
        for domain in ("a.b.google.co.uk", "google.co.uk", "co.uk", "www.abc.noexists", "www.google.co.uk."):
            for options in ({}, {"subdomain": False}, {"format": True}):
                result = all_suffix.extract(domain, **options)
                named = all_suffix.extract(domain, namedtuple=True, **options)
                self.assertIs(type(result), tuple, domain)
                self.assertIsInstance(named, TLDResult, domain)
                self.assertEqual(named, result, domain)

    def test_no_private_suffix_extract(self):
        self.assertExtract([
            ("www.myownblog.blogspot.ca", ("www.myownblog", "blogspot", "ca", "blogspot.ca")),
            ("192.168.1.1.no-ip.co.uk", ("192.168.1.1", "no-ip", "co.uk", "no-ip.co.uk")),
            ("a.b.r.appspot.com", ("a.b.r", "appspot", "com", "appspot.com")),
        ], [no_private_suffix])

    def test_private_suffix_extract(self):
        self.assertExtract([
            ("www.myownblog.blogspot.ca", ("www", "myownblog", "blogspot.ca", "myownblog.blogspot.ca")),
            ("192.168.1.1.no-ip.co.uk", ("192.168.1", "1", "no-ip.co.uk", "1.no-ip.co.uk")),
        ], [all_suffix])

    def test_all_extract(self):
        self.assertExtract([
            ("www.google.co.uk", ("www", "google", "co.uk", "google.co.uk")),
            ("ditu.baidu.com.cn", ("ditu", "baidu", "com.cn", "baidu.com.cn")),
            ("global.prod.fastly.net", ("", "", "global.prod.fastly.net", "")),
            ("www.global.prod.fastly.net", ("", "www", "global.prod.fastly.net", "www.global.prod.fastly.net")),
            ("map.global.prod.fastly.net", ("", "map", "global.prod.fastly.net", "map.global.prod.fastly.net")),
            ("www.map.global.prod.fastly.net",
             ("www", "map", "global.prod.fastly.net", "map.global.prod.fastly.net")),
        ], [all_suffix])

    def test_not_a_suffix_itself(self):
        # fastly.net is on the way to global.prod.fastly.net, and kobe.jp to *.kobe.jp,
        # but they are not in the list themselves.
        self.assertExtract([
            ("fastly.net", ("", "fastly", "net", "fastly.net")),
            ("www.fastly.net", ("www", "fastly", "net", "fastly.net")),
            ("prod.fastly.net", ("prod", "fastly", "net", "fastly.net")),
            ("www.prod.fastly.net", ("www.prod", "fastly", "net", "fastly.net")),
            ("kobe.jp", ("", "kobe", "jp", "kobe.jp")),
        ])

    def test_suffix_below_a_suffix(self):
        self.assertExtract([
            ("appspot.com", ("", "", "appspot.com", "")),
            ("www.appspot.com", ("", "www", "appspot.com", "www.appspot.com")),
            ("r.appspot.com", ("", "r", "appspot.com", "r.appspot.com")),
            ("a.r.appspot.com", ("", "", "a.r.appspot.com", "")),
            ("www.a.r.appspot.com", ("", "www", "a.r.appspot.com", "www.a.r.appspot.com")),
            ("www.r.com", ("www", "r", "com", "r.com")),
        ], [all_suffix])

    def test_suffix_before_its_parent(self):
        self.assertExtract([
            ("fm", ("", "", "fm", "")),
            ("www.radio.fm", ("www", "radio", "fm", "radio.fm")),
            ("www.radio.com.fm", ("www", "radio", "com.fm", "radio.com.fm")),
        ])

    def test_wildcard(self):
        self.assertExtract([
            ("ck", ("", "", "ck", "")),
            ("www.ck", ("", "www", "ck", "www.ck")),
            ("news.www.ck", ("news", "www", "ck", "www.ck")),
            ("big.news.www.ck", ("big.news", "www", "ck", "www.ck")),
            ("below.www.ck", ("below", "www", "ck", "www.ck")),
            ("abc.ck", ("", "", "abc.ck", "")),
            ("123.abc.ck", ("", "123", "abc.ck", "123.abc.ck")),
            ("foo.123.abc.ck", ("foo", "123", "abc.ck", "123.abc.ck")),
        ])

    def test_wildcard_and_longer_suffix(self):
        self.assertExtract([
            ("futurecms.at", ("", "futurecms", "at", "futurecms.at")),
            ("in.futurecms.at", ("", "", "in.futurecms.at", "")),
            ("www.in.futurecms.at", ("", "www", "in.futurecms.at", "www.in.futurecms.at")),
            ("ex.futurecms.at", ("", "", "ex.futurecms.at", "")),
            ("www.ex.futurecms.at", ("", "", "www.ex.futurecms.at", "")),
            ("a.www.ex.futurecms.at", ("", "a", "www.ex.futurecms.at", "a.www.ex.futurecms.at")),
        ], [all_suffix])

    def test_not_tld(self):
        self.assertExtract([
            ("www.abc.noexists", ("", "", "", "")),
            ("localhost", ("", "", "", "")),
            ("192.168.1.1", ("", "", "", "")),
            ("", ("", "", "", "")),
        ])

    def test_only_dot_tld(self):
        self.assertExtract([(".com", ("", "", "com", ""))])

    def test_one_rule(self):
        self.assertExtract([("domain.biz", ("", "domain", "biz", "domain.biz"))])

    def test_only_one_wildcard(self):
        self.assertExtract([
            ("mm", ("", "", "mm", "")),
            ("c.mm", ("", "", "c.mm", "")),
            ("b.c.mm", ("", "b", "c.mm", "b.c.mm")),
        ])

    def test_us_k12(self):
        # k12.ak.us is a public TLD
        self.assertExtract([
            ("ak.us", ("", "", "ak.us", "")),
            ("test.k12.ak.us", ("", "test", "k12.ak.us", "test.k12.ak.us")),
            ("www.test.k12.ak.us", ("www", "test", "k12.ak.us", "test.k12.ak.us")),
        ])

    def test_idn(self):
        self.assertExtract([
            ("食狮.com.cn", ("", "食狮", "com.cn", "食狮.com.cn")),
            ("www.食狮.公司.cn", ("www", "食狮", "公司.cn", "食狮.公司.cn")),
            ("食狮.中国", ("", "食狮", "中国", "食狮.中国")),
        ])

    def test_punycode(self):
        self.assertExtract([
            ("xn--85x722f.com.cn", ("", "xn--85x722f", "com.cn", "xn--85x722f.com.cn")),
            ("www.xn--85x722f.xn--55qx5d.cn",
             ("www", "xn--85x722f", "xn--55qx5d.cn", "xn--85x722f.xn--55qx5d.cn")),
            ("xn--85x722f.xn--fiqs8s", ("", "xn--85x722f", "xn--fiqs8s", "xn--85x722f.xn--fiqs8s")),
        ])

    def test_fully_qualified_domain_name(self):
        self.assertExtract([
            ("www.google.co.uk.", ("www", "google", "co.uk", "google.co.uk")),
            ("co.uk.", ("", "", "co.uk", "")),
            ("www.abc.noexists.", ("", "", "", "")),
            (".", ("", "", "", "")),
        ])

    def test_subdomain_disabled(self):
        for domain in ("a.b.google.co.uk", "a.b.google.co.uk."):
            self.assertEqual(
                all_suffix.extract(domain, subdomain=False), ("", "google", "co.uk", "google.co.uk")
            )

    def test_random_text(self):
        self.assertExtract([
            ("this is a text without a domain", ("", "", "", "")),
            ("Null byte\x00string", ("", "", "", "")),
            ("WWW.GOOGLE.COM", ("", "", "", "")),
            ("a..com", ("", "", "com", "")),
            ("a..ck", ("", "", "ck", "")),
            # labels which look like the special keys of the list or of the trie
            ("*.com", ("", "*", "com", "*.com")),
            ("a.*.ck", ("", "a", "*.ck", "a.*.ck")),
            ("!www.ck", ("", "", "!www.ck", "")),
            ("_END.com", ("", "_END", "com", "_END.com")),
        ])

    def test_format(self):
        self.assertEqual(all_suffix.format(" WWW.Google.CO.UK \n"), "www.google.co.uk")
        self.assertEqual(all_suffix.format("食狮.中国"), "xn--85x722f.xn--fiqs8s")
        self.assertEqual(
            all_suffix.extract("WWW.Google.CO.UK.", format=True), ("www", "google", "co.uk", "google.co.uk")
        )
        self.assertEqual(
            all_suffix.extract("www.食狮.公司.CN", format=True),
            ("www", "xn--85x722f", "xn--55qx5d.cn", "xn--85x722f.xn--55qx5d.cn"),
        )
        self.assertEqual(
            all_suffix.extract("_dmarc.Example.com", format=True), ("_dmarc", "example", "com", "example.com")
        )

    def test_format_dirty(self):
        # idna.encode() refuses these domain names: their valid labels are transformed all the same
        cases = [
            ("_dmarc.食狮.中国", "_dmarc.xn--85x722f.xn--fiqs8s"),
            ("exa mple.中国", "exa mple.xn--fiqs8s"),
            ("a..食狮.中国", "a..xn--85x722f.xn--fiqs8s"),
            (".食狮.中国", ".xn--85x722f.xn--fiqs8s"),
            ("-.中国", "-.xn--fiqs8s"),
            ("x" * 70 + ".食狮.中国", "x" * 70 + ".xn--85x722f.xn--fiqs8s"),
            ("a." * 130 + "食狮.中国", "a." * 130 + "xn--85x722f.xn--fiqs8s"),
            ("_DMARC.食狮。中国", "_dmarc.xn--85x722f.xn--fiqs8s"),
            ("\udcff.com", "\udcff.com"),
            ("食\x00狮.中国", "食\x00狮.xn--fiqs8s"),
        ]
        for domain, expected in cases:
            self.assertEqual(all_suffix.format(domain), expected, domain)
        self.assertEqual(
            all_suffix.extract(" _DMARC.食狮.公司.CN. ", format=True),
            ("_dmarc", "xn--85x722f", "xn--55qx5d.cn", "xn--85x722f.xn--55qx5d.cn"),
        )
        self.assertEqual(
            all_suffix.extract("www.exa mple.中国", format=True, namedtuple=True),
            TLDResult("www", "exa mple", "xn--fiqs8s", "exa mple.xn--fiqs8s"),
        )
        self.assertEqual(all_suffix.extract("\udcff.noexists", format=True), ("", "", "", ""))

    def test_format_never_fails(self):
        alphabet = list("abXY01.-_*@:/ \t\n\x00") + [
            "\udc80", "é", "食狮", "中国", "。", "．", "\ufeff", "\u200d", "İ", "ß", "א", "ا", "١", "·", "com", "xn--",
        ]
        generator = random.Random(0)
        for _ in range(20000):
            domain = "".join(generator.choices(alphabet, k=generator.randint(0, 12)))
            try:
                all_suffix.extract(domain, format=True)
            except Exception as e:
                self.fail("%r: %r" % (domain, e))

    def test_public_suffix_list_file(self):
        with tempfile.NamedTemporaryFile("w", encoding="utf-8-sig", suffix=".dat", delete=False) as fd:
            fd.write("com // comment\r\n\r\n  !城.jp\n// ===BEGIN PRIVATE DOMAINS===\n*.private.com\n"
                     "// ===END PRIVATE DOMAINS===\nnet\n")
        self.addCleanup(os.remove, fd.name)
        public, private, everything = psl.getPublicSuffixList(fd.name)
        self.assertEqual(public, ["com", "!城.jp", "!xn--uis.jp", "net"])
        self.assertEqual(private, ["*.private.com"])
        self.assertEqual(everything, public + private)
        self.assertRaises(OSError, FastTLDExtract, file_path=os.path.join(TESTS, "no_such_file.dat"))


class PublicSuffixListCase(unittest.TestCase):
    """The bundled list, with tests which hold for every version of it."""

    def test_official_test_data(self):
        # test_psl.txt comes from https://github.com/publicsuffix/list/blob/main/tests/test_psl.txt
        # Unlike it, fasttld returns nothing for a TLD which is not in the list,
        # and it does not reject a leading dot.
        differences = (".example.com", "example.example", "b.example.example", "a.b.example.example")
        with open(os.path.join(TESTS, "test_psl.txt"), encoding="utf-8") as fd:
            cases = re.findall(r"^checkPublicSuffix\('(.+)', (?:null|'(.+)')\);$", fd.read(), re.M)
        self.assertEqual(len(cases), 77)
        for extractor in (all_suffix, FastTLDExtract()):
            for domain, domain_name in cases:
                if domain not in differences:
                    self.assertEqual(extractor.extract(domain.lower())[3], domain_name, domain)

    def test_formal_algorithm(self):
        """
        Compare extract() with the algorithm of https://github.com/publicsuffix/list/wiki/Format
        for every suffix of the bundled list, the names below it and the names above it.
        """
        for exclude_private_suffix in (False, True):
            suffixes = psl.getPublicSuffixList()[0 if exclude_private_suffix else 2]
            rules = set(suffix for suffix in suffixes if suffix[0] != "!")
            exceptions = set(suffix[1:] for suffix in suffixes if suffix[0] == "!")
            extract = FastTLDExtract(exclude_private_suffix).extract
            domains = set()
            for suffix in suffixes:
                labels = suffix.lstrip("!").replace("*", "wildcard").split(".")
                for i in range(len(labels)):
                    name = ".".join(labels[i:])
                    domains.update((name, "a." + name, "b.a." + name))
            for domain in domains:
                labels = domain.split(".")
                names = [".".join(labels[i:]) for i in range(len(labels))]  # the longest name first
                exception = [name for name in names if name in exceptions]
                if exception:
                    suffix = exception[0].split(".", 1)[1]
                else:
                    matching = [name for name in names
                                if name in rules or "*." + name.partition(".")[2] in rules]
                    suffix = matching[0] if matching else labels[-1]
                rest = domain[:-len(suffix) - 1]
                domain_name = rest.split(".")[-1] + "." + suffix if rest else ""
                self.assertEqual(extract(domain)[2:], (suffix, domain_name), domain)

    def test_update_is_exported(self):
        self.assertIs(fasttld.update, psl.update)


class UpdateCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.psl_file = os.path.join(tmp.name, "public_suffix_list.dat")
        with open(self.psl_file, "w") as fd:
            fd.write("net\n")
        patch = mock.patch.object(psl, "PSL_FILE", self.psl_file)
        patch.start()
        self.addCleanup(patch.stop)

    def read(self):
        with open(self.psl_file, "rb") as fd:
            return fd.read()

    def urlopen(self, data=NEW_LIST):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = data
        return mock.patch("urllib.request.urlopen", return_value=response)

    def make_old(self):
        four_days_ago = time.time() - 4 * 24 * 3600
        os.utime(self.psl_file, (four_days_ago, four_days_ago))

    def test_update(self):
        with self.urlopen() as urlopen:
            psl.update(show_output=False)
        urlopen.assert_called_once_with(psl.PSL_URL, timeout=mock.ANY)
        self.assertEqual(self.read(), NEW_LIST)
        self.assertEqual(os.listdir(os.path.dirname(self.psl_file)), ["public_suffix_list.dat"])

    def test_update_keeps_the_list_if_the_download_is_incomplete(self):
        for data in (b"", b"<html>Service Unavailable</html>", NEW_LIST[:30]):
            with self.urlopen(data):
                self.assertRaises(ValueError, psl.update, show_output=False)
            self.assertEqual(self.read(), b"net\n")
            self.assertEqual(os.listdir(os.path.dirname(self.psl_file)), ["public_suffix_list.dat"])

    def test_update_keeps_the_list_if_it_cannot_be_replaced(self):
        with self.urlopen(), mock.patch("os.replace", side_effect=OSError("disk full")):
            self.assertRaises(OSError, psl.update, show_output=False)
        self.assertEqual(self.read(), b"net\n")
        self.assertEqual(os.listdir(os.path.dirname(self.psl_file)), ["public_suffix_list.dat"])

    def test_update_of_an_extractor(self):
        extractor = FastTLDExtract()
        self.assertEqual(extractor.extract("www.google.com"), ("", "", "", ""))
        with self.urlopen():
            extractor.update(show_output=False)
        self.assertEqual(extractor.extract("www.google.com"), ("www", "google", "com", "google.com"))

    def test_auto_update(self):
        with mock.patch.dict(os.environ, {"FASTTLD_NO_AUTO_UPDATE": ""}), self.urlopen() as urlopen:
            psl.auto_update()
            urlopen.assert_not_called()  # the list is not 3 days old
            self.make_old()
            psl.auto_update()
            urlopen.assert_called_once()
        self.assertEqual(self.read(), NEW_LIST)

    def test_auto_update_disabled(self):
        self.make_old()
        with self.urlopen() as urlopen:
            psl.auto_update()
        urlopen.assert_not_called()

    def test_auto_update_never_fails(self):
        self.make_old()
        with mock.patch.dict(os.environ, {"FASTTLD_NO_AUTO_UPDATE": ""}):
            with mock.patch("urllib.request.urlopen", side_effect=OSError("no network")) as urlopen:
                psl.auto_update()
                psl.auto_update()
            urlopen.assert_called_once()  # the next try is in 3 days
            self.make_old()
            with mock.patch("os.utime", side_effect=PermissionError("read-only")), self.urlopen() as urlopen:
                psl.auto_update()
            urlopen.assert_not_called()
        self.assertEqual(self.read(), b"net\n")


if __name__ == "__main__":
    unittest.main()
