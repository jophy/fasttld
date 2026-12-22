"""
@author: Jophy and Wu Tingfeng
@file: psl.py

Copyright (c) 2022 Wu Tingfeng
Copyright (c) 2017-2018 Jophy
"""
import os
import time

PSL_URL = "https://publicsuffix.org/list/public_suffix_list.dat"
PSL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "public_suffix_list.dat")


def getPublicSuffixList(file_path=""):
    """
    Read a Public Suffix List file. The default is the list bundled with fasttld.
    IDN suffixes are listed twice, in unicode and in punycode.
    :return: Tuple()
    PublicSuffixList: The common domain suffix. Eg, com,net,org
    PrivateSuffixList: The suffixes of private domains. Eg, blogspot.com
    AllSuffixList: Including all suffix lists above.
    """
    public, private = [], []
    suffix_list = public
    with open(file_path or PSL_FILE, encoding="utf-8-sig") as fd:
        for line in fd:
            line = line.strip()
            if line.startswith("//"):
                if "===BEGIN PRIVATE DOMAINS===" in line:
                    suffix_list = private
                elif "===END PRIVATE DOMAINS===" in line:
                    suffix_list = public
            elif line:
                suffix = line.split(None, 1)[0]  # a rule ends at the first whitespace
                suffix_list.append(suffix)
                if not suffix.isascii():
                    # The "!" of an exception rule is not a part of its first label.
                    mark = "!" if suffix.startswith("!") else ""
                    suffix_list.append(mark + suffix[len(mark):].encode("idna").decode("ascii"))
    return public, private, public + private


def update(show_output=True):
    """
    Update Public Suffix List from https://publicsuffix.org/list/public_suffix_list.dat
    It raises an exception and keeps the current file if the update fails.
    :return:
    """
    from urllib.request import urlopen  # imported here, it would triple the import time of fasttld

    with urlopen(PSL_URL, timeout=10) as response:
        data = response.read()
    if b"===END PRIVATE DOMAINS===" not in data:
        raise ValueError("Incomplete public suffix list from " + PSL_URL)
    # Replace the list in one step: a failed or concurrent update must not damage it.
    tmp_file = f"{PSL_FILE}.{os.getpid()}.tmp"
    try:
        with open(tmp_file, "wb") as fd:
            fd.write(data)
        os.replace(tmp_file, PSL_FILE)
    finally:
        if os.path.exists(tmp_file):
            os.remove(tmp_file)
    if show_output:
        print("Already updated the public suffix list.\nThe file path is:")
        print(PSL_FILE)


def auto_update():
    """
    Update Public Suffix List from https://publicsuffix.org/list/public_suffix_list.dat
    This function will update public_suffix_list.dat file every 3 days.
    It never fails: without network or write permission the current file is kept.
    :return:
    """
    if os.environ.get("FASTTLD_NO_AUTO_UPDATE") == "1":
        return
    try:
        if time.time() - os.path.getmtime(PSL_FILE) > 3 * 24 * 3600:
            # Touch the file first: other processes will not update it at the same time,
            # and a failed update is tried again in 3 days, not at every import.
            os.utime(PSL_FILE)
            update(show_output=False)
    except Exception:
        pass


auto_update()
