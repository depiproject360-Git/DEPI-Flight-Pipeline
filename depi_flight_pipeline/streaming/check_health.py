"""Docker health check for a fresh stream loop or acknowledged producer event."""
import json
import sys
import time
from pathlib import Path

status = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if time.time() - status["updated_at"] > 90 or not status.get("active", True):
    raise SystemExit(1)
