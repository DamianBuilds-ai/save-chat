#!/usr/bin/env python3
"""Run every test:  python3 tests/run_tests.py   (all chats here are made up)."""
import os
import sys
import unittest

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))

if __name__ == "__main__":
    sys.path.insert(0, HERE)
    suite = unittest.defaultTestLoader.discover(HERE)
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    print("Python %s" % sys.version.split()[0])
    sys.exit(0 if result.wasSuccessful() else 1)
