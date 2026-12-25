"""
@author: Jophy and Wu Tingfeng
@file: FastTLDExtract.py

Copyright (c) 2022 Wu Tingfeng
Copyright (c) 2017-2018 Jophy
"""
import collections
import re

import idna

from fasttld.psl import getPublicSuffixList, update

TLDResult = collections.namedtuple("TLDResult", ["subdomain", "domain", "suffix", "domain_name"])

# The key of a trie node where a suffix ends although longer suffixes follow.
# It contains a dot, so no label of a domain name can be equal to it.
_END = "."
_named = tuple.__new__  # _named(TLDResult, result) is faster than TLDResult(*result)
_DOTS = re.compile("[.\u3002\uff0e\uff61]")  # the dots which idna.encode() separates labels at


def _encode_label(label):
    """Convert a label to punycode. A label which is not valid in a domain name is kept as it is."""
    if label.isascii():
        return label
    try:
        return idna.encode(label).decode("ascii")
    except UnicodeError:
        return label


def _insert(trie, suffix):
    """
    Add a suffix of the Public Suffix List to the trie, in any order.
    Eg, com, co.uk, *.ck (wildcard), !www.ck (exception)
    """
    *parents, last = suffix.lstrip("!").split(".")[::-1]
    node = trie
    for label in parents:
        child = node.get(label)
        if child is None:
            child = node[label] = {}
        elif child is True:
            child = node[label] = {_END: True}
        elif child is False:
            return  # nothing below an exception can be a suffix
        node = child
    child = node.get(last)
    if suffix.startswith("!"):
        node[last] = False
    elif child is None:
        node[last] = True
    elif isinstance(child, dict):
        child[_END] = True


class FastTLDExtract:
    def __init__(self, exclude_private_suffix=False, file_path=""):
        self._args = (exclude_private_suffix, file_path)
        self.trie = self._trie_construct(exclude_private_suffix, file_path)

    def update(self, *args, **kwargs):
        update(*args, **kwargs)
        self.trie = self._trie_construct(*self._args)

    def _trie_construct(self, exclude_private_suffix, file_path=""):
        """
        This function for building a trie structure based on Mozilla Public Suffix List.
        In order to construct this, the labels of all suffixes are in a reverse order.
        For example, co.uk -> trie["uk"]["co"]
        Every label of the trie leads to one of:
          True   a suffix ends here and no longer suffix follows
          dict   the labels which may follow; it has the _END key if a suffix ends here too
          False  an exception. Eg, !www.ck: www.ck is not a suffix although *.ck is
        A wildcard is kept as the label "*".
        :return: a trie dict
        """
        tld_trie = {}
        public_suffix_list, _, all_suffix_list = getPublicSuffixList(file_path)
        for suffix in public_suffix_list if exclude_private_suffix else all_suffix_list:
            _insert(tld_trie, suffix)
        for node in tld_trie.values():
            if isinstance(node, dict):
                node[_END] = True  # a TLD is a suffix even if the list only has *.ck
        return tld_trie

    def __call__(self, *args, **kwargs):
        return self.extract(*args, **kwargs)

    def extract(self, domain, subdomain=True, format=False, namedtuple=False):
        """
        Extract suffix and subdomain from a Domain.
        :param domain: A domain name in lower case, not a URL. Eg, www.google.com.hk
        :param subdomain: Output options. Set it to False if the subdomain is not needed.
        :param format: To format the domain string first, see format().
        :param namedtuple: Output options. Set it to True to get a TLDResult. It is a bit slower.
        :return: Tuple(subdomain, domain, suffix, domain_name)
        >>> FastTLDExtract().extract('www.google.com.hk')
        ('www', 'google', 'com.hk', 'google.com.hk')
        >>> FastTLDExtract().extract('www.google.com.hk', namedtuple=True)
        TLDResult(subdomain='www', domain='google', suffix='com.hk', domain_name='google.com.hk')
        """
        if format:
            domain = self.format(domain)
        labels = domain.split(".")
        # Walk down the trie from the last label. labels[start:] is the longest suffix found.
        count = start = index = len(labels)
        node = self.trie
        while index:
            index -= 1
            label = labels[index]
            child = node.get(label)
            if child is None:
                if label and "*" in node:
                    start = index
                break
            if child is True:
                start = index
                break
            if child is False:
                start = index + 1
                break
            if _END in child or "*" in node:
                start = index
            node = child

        if start == count:
            if domain.endswith("."):
                # a fully qualified domain name. Eg, www.google.com.
                return self.extract(domain.rstrip("."), subdomain, namedtuple=namedtuple)
            result = ("", "", "", "")
        else:
            ret_suffix = labels[start] if start == count - 1 else ".".join(labels[start:])
            ret_domain = labels[start - 1] if start else ""
            if ret_domain:
                ret_domain_name = f"{ret_domain}.{ret_suffix}"
                if subdomain and start > 1:
                    # labels[0] is the whole subdomain most of the time. Eg, www
                    ret_subdomain = labels[0] if start == 2 else domain[: -len(ret_domain_name) - 1]
                else:
                    ret_subdomain = ""
                result = (ret_subdomain, ret_domain, ret_suffix, ret_domain_name)
            else:
                result = ("", "", ret_suffix, "")
        return _named(TLDResult, result) if namedtuple else result

    def format(self, domain):
        """
        Now we provide simple rules to format strings.
        eg. strip whitespace, lower case, punycode transform
        It never fails on a string: the labels which cannot be transformed are kept as they are.
        :param domain:
        :return: domain
        """
        domain = domain.strip().lower()
        if domain.isascii():
            return domain
        # Punycode costs too much time! Make sure you really need it.
        try:
            return idna.encode(domain).decode("ascii")
        except UnicodeError:
            # Dirty data. Eg, _dmarc.食狮.中国 or an empty label: transform what can be.
            return ".".join([_encode_label(label) for label in _DOTS.split(domain)])
