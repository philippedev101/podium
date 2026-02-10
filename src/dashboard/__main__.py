"""Entry point for `python -m dashboard`."""

import sys

from dashboard.main import main

sys.exit(main("dev"))
