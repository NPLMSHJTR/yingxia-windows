"""PyInstaller entry launcher avoiding package-relative import issues."""

import sys

from yingxia.__main__ import main

if __name__ == "__main__":
    sys.exit(main())
