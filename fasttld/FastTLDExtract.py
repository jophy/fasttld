#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
@author: Jophy and Wu Tingfeng
@file: psl.py

Copyright (c) 2022 Wu Tingfeng
Copyright (c) 2017-2018 Jophy
"""
import re
import socket
from collections import namedtuple

import idna

from fasttld.psl import getPublicSuffixList, update

IP_RE = re.compile(
    r"^(([0-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-5])\.){3}"
    r"([0-9]|[1-9][0-9]|1[0-9]{2}|2[0-4][0-9]|25[0-5])$"
)

# Characters valid in scheme names
SCHEME_RE = re.compile(r"^[A-Za-z0-9+-.]+://")

# Pre-bound helpers for the hot path of FastTLDExtract.extract()
_SCHEME_FULLMATCH = re.compile(r"[A-Za-z0-9+-.]+\Z").match
_COMMON_SCHEMES = frozenset(["http", "https", "ftp"])
_PATH_START_SEARCH = re.compile(r"[/?#]").search
_HOST_END_SEARCH = re.compile(r"[:/?&#]").search
_IP_MATCH = IP_RE.match
_DIGITS = frozenset("0123456789")
_new = tuple.__new__

TLDResult = namedtuple(
    "TLDResult",
    [
        "scheme",
        "userinfo",
        "subdomain",
        "domain",
        "suffix",
        "port",
        "path",
        "domain_name",
    ],
)


def looks_like_ip(maybe_ip):
    """Does the given str look like an IP address?"""
    try:
        socket.inet_aton(maybe_ip)
        return True
    except socket.error:  # for Python 2 compatibility
        pass
    except (AttributeError, UnicodeError, ValueError):
        if IP_RE.match(maybe_ip):
            return True

    return False


def check_numeric(maybe_numeric):
    try:
        int(maybe_numeric)
    except ValueError:
        return False
    return True


class FastTLDExtract(object):
    def __init__(self, exclude_private_suffix=False, file_path=""):
        self.trie = self._trie_construct(exclude_private_suffix, file_path)

    def update(self, *args, **kwargs):
        update(*args, **kwargs)

    def nested_dict(self, dic, keys):
        """
        The idea of this function is based on https://stackoverflow.com/questions/13687924
        :param dic:
        :param keys:
        :return:
        """
        end = False
        for key in keys[:-1]:
            dic_bk = dic
            if key not in dic:
                dic[key] = {}
            dic = dic[key]
            if isinstance(dic, bool):
                end = True
                dic = dic_bk
                dic[keys[-2]] = {"_END": True, keys[-1]: True}
        if not end:
            dic[keys[-1]] = True

    def _trie_construct(self, exclude_private_suffix, file_path=""):
        """
        This function for building a trie structure based on Mozilla Public Suffix List.
        In order to construct this, all suffixes sorted in a reverse order.
        For example, www.google.com -> com.google.www
        :return: a trie dict
        """
        tld_trie = {}
        PublicSuffixList, PrivateSuffixList, AllSuffixList = getPublicSuffixList(file_path)
        SuffixList = PublicSuffixList if exclude_private_suffix else AllSuffixList
        for suffix in SuffixList:
            if "." in suffix:
                sp = suffix.split(".")
                sp.reverse()
                self.nested_dict(tld_trie, sp)
            else:
                tld_trie[suffix] = {"_END": True}
        for key, val in tld_trie.items():
            if len(val) == 1 and "_END" in val:
                tld_trie[key] = True
        return tld_trie

    def __call__(self, *args, **kwargs):
        return self.extract(*args, **kwargs)

    def extract(self, raw_url, subdomain=True, format=False):
        """
        Extract suffix and subdomain from a Domain.
        :param raw_url:
        :param subdomain: Output options. This option will reduce efficiency. Maybe 10%
        :param format: To format raw_url string.
        :return: NamedTuple(scheme, userinfo, subdomain, domain, suffix, port, path, domain_name)
        >>> FastTLDExtract.extract('www.google.com.hk', subdomain=True)
        >>> TLDResult(scheme='', userinfo='', subdomain='www', domain='google', suffix='com.hk', port='', path='', domain_name='google.com.hk')

        >>> FastTLDExtract.extract('127.0.0.1', subdomain=True)
        >>> TLDResult(scheme='', userinfo='', subdomain='', domain='127.0.0.1', suffix='', port='', path='', domain_name='127.0.0.1')

        The host is matched case-insensitively: subdomain, domain, suffix and domain_name are
        returned in lower case, the other fields as they were given. Only an IPv4 address in
        strict dotted-decimal notation is taken for an IP address.
        """
        ret_scheme = ret_userinfo = ret_port = ret_path = ""
        if format:
            raw_url = self.format(raw_url)

        # Reference: https://en.wikipedia.org/wiki/Uniform_Resource_Identifier#Syntax
        netloc = raw_url.strip(". \n\t\r\uFEFF")  # \u200b\u200c\u200d

        # Extract URL scheme
        idx = netloc.find("://")
        if idx > 0:
            scheme = netloc[:idx]
            if scheme in _COMMON_SCHEMES or _SCHEME_FULLMATCH(scheme) is not None:
                ret_scheme = netloc[:idx + 3]
                netloc = netloc[idx + 3:]

        # Extract URL userinfo. Only the authority (everything before the first
        # "/", "?" or "#") may hold it, and its last "@" is the delimiter.
        if "@" in netloc:
            idx = netloc.rfind("@")
            ret_userinfo = netloc[:idx]
            if "/" in ret_userinfo or "?" in ret_userinfo or "#" in ret_userinfo:
                # that "@" is past the authority, look for one inside it
                idx = netloc.rfind("@", 0, _PATH_START_SEARCH(netloc).start())
                ret_userinfo = netloc[:idx] if idx != -1 else ""
            if idx != -1:
                netloc = netloc[idx + 1:]

        # Separate URL host from subcomponents thereafter, then extract port and path if any
        match = _HOST_END_SEARCH(netloc)
        if match is not None:
            idx = match.start()
            after_host = netloc[idx:]
            netloc = netloc[:idx]
            path_start_index = after_host.find("/")
            invalid_port = False
            if after_host[0] == ":":
                if path_start_index == -1:
                    maybe_port = after_host[1:]
                else:
                    maybe_port = after_host[1:path_start_index]
                try:
                    invalid_port = not 0 <= int(maybe_port) <= 65535
                except ValueError:
                    invalid_port = True
                if not invalid_port:
                    ret_port = maybe_port
            if not invalid_port and path_start_index != -1:
                ret_path = after_host[path_start_index + 1:]

        # Hostnames are case-insensitive, and the Public Suffix List is lower case.
        netloc = netloc.lower()

        # Determine if the host is an IPv4 address in strict dotted-decimal notation
        if (
            netloc
            and netloc[-1] in _DIGITS
            and netloc[0] in _DIGITS
            and _IP_MATCH(netloc) is not None
        ):
            return _new(
                TLDResult,
                (ret_scheme, ret_userinfo, "", netloc, "", ret_port, ret_path, netloc),
            )

        # Walk the trie from the rightmost label, counting the labels of the suffix.
        labels = netloc.split(".")
        len_labels = len(labels)
        len_suffix = 0
        node = self.trie  # define the root node
        idx = len_labels - 1
        while idx >= 0:
            if node is True:  # or alternatively if type(node) is not dict:
                # This node is an end node.
                break

            label = labels[idx]

            # This node has sub-nodes and maybe an end-node.
            # eg. cn -> (cn, gov.cn)
            if "_END" in node:
                # check if there is a sub node
                # eg. gov.cn
                sub_node = node.get(label)
                if sub_node is not None:
                    len_suffix += 1
                    node = sub_node
                    idx -= 1
                    continue

            if "*" in node:
                # check if there is a sub node
                # eg. www.ck
                if ("!" + label) not in node:
                    len_suffix += 1
                break

            # check a TLD in PSL
            sub_node = node.get(label)
            if sub_node is None:
                break
            len_suffix += 1
            node = sub_node
            idx -= 1

        if len_suffix == 0:
            return _new(
                TLDResult, (ret_scheme, ret_userinfo, "", "", "", ret_port, ret_path, "")
            )

        if len_suffix == 1:
            ret_suffix = labels[-1]
        else:
            ret_suffix = ".".join(labels[len_labels - len_suffix:])

        if len_suffix == len_labels:
            # The host is a suffix on its own.
            return _new(
                TLDResult,
                (ret_scheme, ret_userinfo, "", "", ret_suffix, ret_port, ret_path, ""),
            )

        ret_domain = labels[len_labels - len_suffix - 1]
        ret_subdomain = ""
        if subdomain and len_suffix + 1 < len_labels:
            ret_subdomain = netloc[: -(len(ret_domain) + len(ret_suffix) + 2)]

        return _new(
            TLDResult,
            (
                ret_scheme,
                ret_userinfo,
                ret_subdomain,
                ret_domain,
                ret_suffix,
                ret_port,
                ret_path,
                ret_domain + "." + ret_suffix if ret_domain else "",
            ),
        )

    def format(self, raw_url):
        """
        Now we provide simple rules to format strings.
        eg. lower case, punycode transform
        Todo:
        1.URL Parser to extract domain.
        2.idna domain parser
        :param raw_url:
        :return: input
        """
        # idna_url = idna.encode(raw_url.strip().lower()).decode()
        # input_ = urlparse.urlparse(idna_url).netloc
        # if '//' in input_:
        #     _, _, input_ = input_.rpartition('//')
        # if '/' in input_:
        #     input_, _, _ = input_.lpartition('//')
        # return input_
        # Punycode costs too much time! Make sure you really need it.

        return idna.encode(raw_url.strip().lower()).decode()
