"""Allow "python -m fsmforge" as an alternative to the fsmforge command."""

import sys

from fsmforge.cli import main

sys.exit(main())
