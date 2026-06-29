"""Put ``src/`` on the path so the scripts run from a checkout without installation.

(If you `pip install -e .`, this is a no-op.)
"""
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "src"
if SRC.exists() and str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))
