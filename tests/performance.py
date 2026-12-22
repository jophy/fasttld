"""
Performance comparison with similar modules
@author: Jophy and Wu Tingfeng
@file: performance.py

Copyright (c) 2022 Wu Tingfeng
Copyright (c) 2017-2018 Jophy

Usage: pip install tldextract tld && python tests/performance.py
"""
import timeit

import tldextract
from fasttld import FastTLDExtract
from tld import get_tld

cases = ['jophy.com', 'www.baidu.com.cn', 'jo.noexist']
number = 1000000

# Every module works with its bundled list, including the private domains.
fasttld_extract = FastTLDExtract().extract
tldextract_extract = tldextract.TLDExtract(suffix_list_urls=(), include_psl_private_domains=True)

test_cases = [
    ('fasttld', fasttld_extract, {}),
    ('tldextract', tldextract_extract, {}),
    ('tld', get_tld, {'fix_protocol': True, 'fail_silently': True, 'as_object': True}),
]

if __name__ == '__main__':
    for module, extractor, kwargs in test_cases:
        for case in cases:
            seconds = min(timeit.repeat('extractor(case, **kwargs)', globals=globals(), number=number, repeat=5))
            print("%s on '%s' : %.2fs" % (module, case, seconds))
        print("")
