from __future__ import annotations

import sys
import unittest
from pathlib import Path


def main() -> int:
    args = [arg for arg in sys.argv[1:] if not arg.startswith("-")]
    start_dirs = args or ["."]
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()
    for start in start_dirs:
        path = Path(start)
        if path.is_file():
            suite.addTests(loader.discover(str(path.parent), pattern=path.name))
        else:
            suite.addTests(loader.discover(str(path)))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
