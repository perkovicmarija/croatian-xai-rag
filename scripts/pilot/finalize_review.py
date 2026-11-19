"""Final pilot annotations from the review decisions (see croer/review/finalize.py).

    PYTHONPATH=src /lustre/scratch/mperkovi2/venvs/dev/bin/python scripts/pilot/finalize_review.py
"""

import sys

from croer.review.finalize import main

if __name__ == "__main__":
    sys.exit(main())
