"""
Reliability harness: runs the RAG pipeline over every profile and reports a
pass/fail table plus average confidence.

    python -m src.evaluate --offline    # deterministic, no API key
    python -m src.evaluate              # live, calls Claude

Writes the table to evaluation_report.md and prints it.
"""

import argparse
import sys
from pathlib import Path

try:
    from src.generator import (
        ClaudeSongWriter, GenerationError, StubSongWriter,
        configure_logging, generate_song,
    )
    from src.main import PROFILES
    from src.recommender import load_songs
except ModuleNotFoundError:
    from generator import (
        ClaudeSongWriter, GenerationError, StubSongWriter,
        configure_logging, generate_song,
    )
    from main import PROFILES
    from recommender import load_songs

ROOT = Path(__file__).resolve().parent.parent
REPORT_PATH = ROOT / "evaluation_report.md"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true",
                        help="use the deterministic stub writer")
    args = parser.parse_args()
    configure_logging()

    songs = load_songs(str(ROOT / "data" / "songs.csv"))
    rows, passed = [], 0

    for name, prefs in PROFILES.items():
        # A fresh writer per profile so stub call counts stay independent.
        try:
            writer = StubSongWriter() if args.offline else ClaudeSongWriter()
            result = generate_song(prefs, songs, writer, k=5)
        except GenerationError as exc:
            rows.append((name, "—", "0%", 1, "ERROR", str(exc)[:60]))
            continue

        passed += bool(result["accepted"])
        rows.append((
            name,
            result["song"]["title"],
            f"{result['confidence']:.0%}",
            len(result["attempts"]),
            "PASS" if result["accepted"] else "FAIL",
            f"{result['generated_score']:.2f} vs "
            f"{result['best_retrieved_score']:.2f}",
        ))

    header = (
        "| Profile | Generated title | Confidence | Attempts | Result "
        "| Generated vs best catalog score |\n"
        "|---|---|---|---|---|---|\n"
    )
    body = "".join(f"| {' | '.join(str(c) for c in row)} |\n" for row in rows)
    avg = (sum(int(r[2].rstrip('%')) for r in rows) / len(rows) / 100) if rows else 0
    summary = (
        f"\n**{passed} of {len(rows)} profiles passed validation.** "
        f"Average confidence {avg:.0%}. "
        f"Mode: {'offline stub' if args.offline else 'live Claude'}.\n"
    )

    report = f"# Evaluation Report\n\n{header}{body}{summary}"
    REPORT_PATH.write_text(report, encoding="utf-8")
    print(report)
    print(f"Wrote {REPORT_PATH}")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
