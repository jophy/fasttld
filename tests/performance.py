#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
Performance comparison with similar modules

Usage: python tests/performance.py [num_iterations]

tldextract and tld are compared against only if they are installed.

@author: Jophy and Wu Tingfeng
@file: performance.py

Copyright (c) 2022 Wu Tingfeng
Copyright (c) 2017-2018 Jophy
"""

import sys
import time

from fasttld import FastTLDExtract

try:
    import tldextract
except ImportError:
    tldextract = None

try:
    from tld import get_tld
except ImportError:
    get_tld = None

cases = [
         'jophy.com',
         'www.baidu.com.cn',
         'jo.noexist',
         'https://maps.google.com.ua/a/long/path?query=42',
         '1.1.1.1', 'https://192.168.1.1',
         'https://some-user@a.long.subdomain.ox.ac.uk:5000/a/b/c/d/e/f/g/h/i?id=42',
         'wWw.GoOgLe.cOm'
        ]

if sys.version_info.major == 2:
    range = xrange  # type: ignore # noqa: F821

num_iterations = int(sys.argv[1]) if len(sys.argv) > 1 else 10000000

timer = getattr(time, 'perf_counter', time.time)

t = FastTLDExtract(exclude_private_suffix=True)

test_cases = [('fasttld_with_subdomains',
              t.extract,
              {'subdomain': True})]
if tldextract is not None:
    test_cases.append(('tldextract',
                       tldextract.extract,
                       {}))
if get_tld is not None:
    test_cases.append(('tld',
                       get_tld,
                       {'fix_protocol': True, 'fail_silently': True}))
test_cases.append(('fasttld_without_subdomains',
                   t.extract,
                   {'subdomain': False}))

for test_case in test_cases:
    module, extractor, kwargs = test_case
    for url in cases:
        t1 = timer()
        for i in range(num_iterations):
            extractor(url, **kwargs)  # type: ignore
        print("%s on '%s' : %.2fs" % (module, url, timer() - t1))
    print("")
