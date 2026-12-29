#!/usr/bin/env python3
"""Every test on its own, six at a time. They share nothing, so the order does not matter.   python3 -B tests/all.py [word]"""
import concurrent.futures
import pathlib
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve().parent


def names(suite):
    for item in suite:
        yield from names(item) if isinstance(item, unittest.TestSuite) else [item.id()]


def one(name):
    try:
        done = subprocess.run([sys.executable, "-B", "-m", "unittest", name], cwd=HERE, capture_output=True, text=True, timeout=90)
    except subprocess.TimeoutExpired:
        return name, 1, "did not end in 90 seconds"
    return name, done.returncode, done.stderr


word = (sys.argv[1:] or [""])[0]
found = sorted({name for name in names(unittest.defaultTestLoader.discover(str(HERE))) if word in name})
with concurrent.futures.ThreadPoolExecutor(6) as crew:
    bad = [(name, told) for name, code, told in crew.map(one, found) if code]
for name, told in bad:
    print(f"FAILED {name}\n{told[-1500:]}")
print(f"{len(found) - len(bad)} of {len(found)} tests passed")
sys.exit(1 if bad or not found else 0)
