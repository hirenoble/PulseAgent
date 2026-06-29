"""Console / file delivery (demo). Prints the digest and writes it to data/outputs/."""
from __future__ import annotations

from pathlib import Path

from ..logging_config import get_logger
from ..models import Digest

log = get_logger("delivery.console")


class ConsoleDelivery:
    def __init__(self, output_dir: str = "data/outputs") -> None:
        self._dir = Path(output_dir)

    def send(self, digest: Digest, body: str) -> None:
        self._dir.mkdir(parents=True, exist_ok=True)
        out = self._dir / f"digest_{digest.id}.md"
        out.write_text(body, encoding="utf-8")
        log.info("digest written to %s", out)
        print("\n" + "=" * 72)
        print(body)
        print("=" * 72 + "\n")
