"""ID + timestamp helpers — mirrors the old lib/ids.ts."""

import time
import uuid


def new_id() -> str:
    return str(uuid.uuid4())


def now() -> int:
    return int(time.time() * 1000)
