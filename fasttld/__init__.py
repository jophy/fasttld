"""
@author: Jophy and Wu Tingfeng
@file: __init__.py

Copyright (c) 2022 Wu Tingfeng
Copyright (c) 2017-2018 Jophy
"""

from fasttld.FastTLDExtract import FastTLDExtract, TLDResult
from fasttld.psl import update

__all__ = ["FastTLDExtract", "TLDResult", "update"]
