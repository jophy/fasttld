# fasttld

[![PyPI version](https://badge.fury.io/py/fasttld.svg)](https://badge.fury.io/py/fasttld)
[![License](https://img.shields.io/badge/license-MIT-brightgreen)](LICENSE)

**fasttld** is a high performance [top level domains (TLD)](https://en.wikipedia.org/wiki/Top-level_domain) extraction module based on the compressed [trie](https://en.wikipedia.org/wiki/Trie) data structure
implemented with the builtin python `dict()`.

![Trie](https://upload.wikimedia.org/wikipedia/commons/b/be/Trie_example.svg)

## Background

The goal of **fasttld** is to extract [top level domains (TLDs)](https://en.wikipedia.org/wiki/Top-level_domain) from millions of domain names (from DNS data, for example) efficiently. In the other words, we extract `com` and `google.com` from `www.google.com`.

Running something like **".".join(domain.split('.')[1::])** is not a viable solution, for example, `maps.baidu.com.cn`
would give us the wrong result `baidu.com.cn` instead of `com.cn`.

The **fasttld** module solves this problem by using the regularly-updated [Mozilla Public Suffix List](http://www.publicsuffix.org) and the [trie](https://en.wikipedia.org/wiki/Trie) data structure to efficiently extract subdomains, domains, and TLDs from domain names.

**fasttld** also supports extraction of private domains listed in the [Mozilla Public Suffix List](http://www.publicsuffix.org) like 'blogspot.com' and 'github.io'.

## Installation

You can install fasttld from PyPI.

```bash
pip install fasttld
```

or build from source

```bash
git clone https://github.com/jophy/fasttld.git && cd fasttld
pip install .
```

fasttld needs Python 3.9 or later.

## Usage

```python
>>> from fasttld import FastTLDExtract
>>> t = FastTLDExtract()
>>> res = t.extract("www.google.com.hk")
>>> res
('www', 'google', 'com.hk', 'google.com.hk')
>>> subdomain, domain, suffix, domain_name = res
>>> domain_name
'google.com.hk'
```

extract() returns a tuple `(subdomain, domain, suffix, domain_name)`.

- If the TLD is not in the Mozilla Public Suffix List (`www.google.noexists`, `localhost`, `192.168.1.1`), all of them are empty strings.
- If the domain name is a suffix itself (`com.hk`), only `suffix` is set.

Create `FastTLDExtract()` only once and reuse it. It takes a moment to build the trie.

## Named tuple output

A plain tuple is the fastest. If you prefer to access the result by name, set `namedtuple=True`. It is a bit slower.

```python
>>> res = t.extract("www.google.com.hk", namedtuple=True)
>>> res
TLDResult(subdomain='www', domain='google', suffix='com.hk', domain_name='google.com.hk')
>>> res.domain_name
'google.com.hk'
```

## Input format

extract() takes a domain name, not a URL. The domain name must be in lower case. IDN are accepted both in unicode (`食狮.中国`) and in punycode (`xn--85x722f.xn--fiqs8s`). A trailing dot (`www.google.com.hk.`) is ignored.

If your domain names are not that clean, set `format=True`. It strips the whitespace, and converts the domain name to lower case and to punycode before the extraction. It costs some time.

```python
>>> t.extract(" WWW.Google.COM.HK ", format=True)
('www', 'google', 'com.hk', 'google.com.hk')
>>> t.extract("www.食狮.中国", format=True)
('www', 'xn--85x722f', 'xn--fiqs8s', 'xn--85x722f.xn--fiqs8s')
```

`format=True` does not fail on dirty data. A label which is not valid in a domain name, and cannot be converted to punycode, is kept as it is.

```python
>>> t.extract("_dmarc.食狮.中国", format=True)
('_dmarc', 'xn--85x722f', 'xn--fiqs8s', 'xn--85x722f.xn--fiqs8s')
```

If you have URLs, parse them first.

```python
>>> from urllib.parse import urlsplit
>>> t.extract(urlsplit("https://www.google.com.hk:8080/search?q=fasttld").hostname)
('www', 'google', 'com.hk', 'google.com.hk')
```

## Update the Mozilla Public Suffix List local copy

Whenever **fasttld** is imported, it will automatically update the local copy of the Mozilla Public Suffix List if it is more than 3 days old.
If the update is not possible (no network, no permission to write the file), **fasttld** keeps using the local copy.
You can also run the update process manually via the following commands.

```python
>>> import fasttld
>>> fasttld.update()
```

or

```python
>>> from fasttld import FastTLDExtract
>>> t = FastTLDExtract()
>>> t.update()  # t uses the new list, too
```

The automatic update can be disabled by setting the environment variable `FASTTLD_NO_AUTO_UPDATE` to `1`.

## Specify Mozilla Public Suffix List file

You can also specify your own public suffix list file.

```python
>>> from fasttld import FastTLDExtract
>>> FastTLDExtract(file_path='/path/to/psl/file').extract('domain', subdomain=False)
```

## Disable subdomain output

If you do not need to extract subdomains, you can disable subdomain output with `subdomain=False`.

```python
>>> from fasttld import FastTLDExtract
>>> FastTLDExtract().extract('domain', subdomain=False) # set subdomain=False
```

## Optional: Exclude private domains

According to the [Mozilla.org wiki](https://wiki.mozilla.org/Public_Suffix_List/Uses), the Mozilla Public Suffix List contains private domains like `blogspot.com` and `github.io` because some registered domain owners wish to delegate subdomains to mutually-untrusting parties, and find that being added to the PSL gives their solution more favourable security properties.

By default, **fasttld** treats private domains as TLDs (i.e. `exclude_private_suffix=False`)

```python
>>> from fasttld import FastTLDExtract
>>> FastTLDExtract().extract('news.blogspot.com')  # blogspot.com is treated as a TLD
('', 'news', 'blogspot.com', 'news.blogspot.com')
```

You can instruct **fasttld** to exclude private domains by setting `exclude_private_suffix=True`

```python
>>> FastTLDExtract(exclude_private_suffix=True).extract('news.blogspot.com')  # com is recognised as the TLD now
('news', 'blogspot', 'com', 'blogspot.com')
```

## Speed Comparison

Similar modules include [tldextract](https://github.com/john-kurkowski/tldextract) and [tld](https://github.com/barseghyanartur/tld).

### Test conditions

Initialize the module class once, then call its extract function one million times. Measure the time taken. See [tests/performance.py](tests/performance.py).

### Test environment

Python 3.13, Linux x86_64 virtual machine, tldextract 5.4.0, tld 0.13.2

### Test results

| **module\case** | `jophy.com` | `www.baidu.com.cn` | `jo.noexist` |
|-----------------|-------------|--------------------|--------------|
| fasttld         | 0.41s       | 0.59s              | 0.22s        |
| tldextract      | 1.51s       | 1.76s              | 1.21s        |
| tld             | 1.96s       | 2.25s              | 1.24s        |

**fasttld** is **3 to 5** times faster than the other modules.

## License

**fasttld** is under the MIT License. The bundled copy of the Mozilla Public Suffix List (`fasttld/public_suffix_list.dat`) is under the Mozilla Public License 2.0.
