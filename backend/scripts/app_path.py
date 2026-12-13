"""Import side effect only: make `import app...` work when a script is run as `python scripts/x.py`."""
import sys
from pathlib import Path

def add_backend_to_path():
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

add_backend_to_path()
