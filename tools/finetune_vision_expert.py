from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare a vision expert adapter fine-tuning job.")
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--knowledge", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--dry-run", action="store_true", default=True)
    args = parser.parse_args()

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    metadata = {
        "status": "planned",
        "manifest": args.manifest,
        "knowledge": args.knowledge,
        "output": str(output),
        "note": "Replace this placeholder with the server-side multimodal fine-tuning routine.",
    }
    (output / "adapter_job.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(metadata, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
