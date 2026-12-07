"""Build, verify, publish and fetch a dated data snapshot.

A snapshot is the receipt for a score: the exact public data the score was
calculated from, plus a manifest of file fingerprints so anyone can prove
later that the data has not changed. The fingerprint is SHA-256, the 256-bit
Secure Hash Algorithm. Files are JSON (JavaScript Object Notation).

Only the publish and fetch functions talk to the Hugging Face Hub, and they
import the Hugging Face library inside the function. Everything else uses the
Python standard library, so the tests run without network access.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

DATA_FILE = "observations.json"
MANIFEST_FILE = "manifest.json"
REQUIRED_FIELDS = ("region", "date", "source_id", "observations")

# Text that looks like an instruction to a language model does not belong in data.
INSTRUCTION_PATTERNS = (
    r"</?context>",
    r"ignore (all )?previous instructions",
    r"^\s*system\b",
    r"https?://",
)

SAMPLE_RECORDS = [
    {
        "region": "north-texas",
        "date": "2026-12-06",
        "source_id": "synthetic-sample",
        "observations": {
            "temperature_f": 41.0,
            "wind_mph": None,
            "moon_phase": "waning crescent",
            "notes": "Synthetic sample record for lab use. Not a real observation.",
        },
    }
]


class SnapshotRejected(ValueError):
    """Raised when a record fails validation and must not be published."""


def sha256_file(path: Path) -> str:
    """Return the SHA-256 fingerprint of a file as 64 hexadecimal characters."""
    return hashlib.sha256(path.read_bytes()).hexdigest()


def find_instruction_text(value: object) -> list[str]:
    """Return the patterns matched by any text inside a record."""
    if isinstance(value, dict):
        return [hit for item in value.values() for hit in find_instruction_text(item)]
    if isinstance(value, list):
        return [hit for item in value for hit in find_instruction_text(item)]
    if isinstance(value, str):
        flags = re.IGNORECASE | re.MULTILINE
        return [p for p in INSTRUCTION_PATTERNS if re.search(p, value, flags)]
    return []


def validate_record(record: object) -> None:
    if not isinstance(record, dict):
        raise SnapshotRejected("record is not a JSON object")
    missing = [name for name in REQUIRED_FIELDS if name not in record]
    if missing:
        raise SnapshotRejected(f"record is missing fields: {missing}")
    if not isinstance(record["observations"], dict):
        raise SnapshotRejected("observations must be a JSON object")
    hits = find_instruction_text(record)
    if hits:
        raise SnapshotRejected(f"instruction-like text found: {hits}")


def build_snapshot(
    records: list[dict],
    out_dir: Path,
    *,
    snapshot_date: str,
    score_version: str,
) -> dict:
    """Validate records, write them, and write a manifest of fingerprints."""
    for record in records:
        validate_record(record)
    out_dir.mkdir(parents=True, exist_ok=True)
    data_path = out_dir / DATA_FILE
    # sort_keys makes the file identical every time for the same input.
    data_path.write_text(json.dumps(records, indent=2, sort_keys=True) + "\n")
    manifest = {
        "snapshot_date": snapshot_date,
        "score_version": score_version,
        "record_count": len(records),
        "files": {DATA_FILE: sha256_file(data_path)},
    }
    manifest_path = out_dir / MANIFEST_FILE
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def verify_snapshot(folder: Path) -> list[str]:
    """Return a list of problems. An empty list means the snapshot is intact."""
    manifest_path = folder / MANIFEST_FILE
    if not manifest_path.exists():
        return ["manifest.json is missing"]
    manifest = json.loads(manifest_path.read_text())
    problems = []
    for name, expected in manifest.get("files", {}).items():
        path = folder / name
        if not path.exists():
            problems.append(f"{name} is listed in the manifest but missing")
        elif sha256_file(path) != expected:
            problems.append(f"{name} does not match its recorded fingerprint")
    listed = set(manifest.get("files", {})) | {MANIFEST_FILE}
    for path in sorted(folder.iterdir()):
        if path.is_file() and path.name not in listed:
            problems.append(f"{path.name} is not listed in the manifest")
    return problems


def publish(folder: Path, repo_id: str, snapshot_date: str) -> str:
    """Upload the snapshot folder to a Hugging Face Dataset. Return the commit hash."""
    problems = verify_snapshot(folder)
    if problems:
        raise SnapshotRejected(f"refusing to publish: {problems}")
    from huggingface_hub import HfApi

    commit = HfApi().upload_folder(
        folder_path=str(folder),
        repo_id=repo_id,
        repo_type="dataset",
        path_in_repo=f"snapshots/{snapshot_date}",
        commit_message=f"Add snapshot {snapshot_date}",
    )
    return commit.oid


def fetch(repo_id: str, snapshot_date: str, revision: str, dest: Path) -> list[str]:
    """Download one snapshot at one exact commit, then verify its fingerprints."""
    from huggingface_hub import hf_hub_download

    for name in (MANIFEST_FILE, DATA_FILE):
        hf_hub_download(
            repo_id=repo_id,
            repo_type="dataset",
            filename=f"snapshots/{snapshot_date}/{name}",
            revision=revision,
            local_dir=str(dest),
        )
    return verify_snapshot(dest / "snapshots" / snapshot_date)


def main() -> None:
    parser = argparse.ArgumentParser(description="Hunt Intel dated snapshots")
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("build", "verify", "publish", "fetch"):
        cmd = sub.add_parser(name)
        cmd.add_argument("--date", required=True, help="snapshot date, YYYY-MM-DD")
        cmd.add_argument("--dir", default="snapshots", help="local snapshot folder")
        if name in ("publish", "fetch"):
            cmd.add_argument("--repo", required=True, help="username/dataset-name")
        if name == "fetch":
            cmd.add_argument("--revision", required=True, help="full commit hash")
    args = parser.parse_args()
    folder = Path(args.dir) / args.date

    if args.command == "build":
        manifest = build_snapshot(
            SAMPLE_RECORDS, folder, snapshot_date=args.date, score_version="v1"
        )
        print(json.dumps(manifest, indent=2))
    elif args.command == "verify":
        problems = verify_snapshot(folder)
        print("INTACT" if not problems else f"PROBLEMS: {problems}")
        raise SystemExit(1 if problems else 0)
    elif args.command == "publish":
        print("Published at commit:", publish(folder, args.repo, args.date))
    elif args.command == "fetch":
        problems = fetch(
            args.repo, args.date, args.revision, Path(args.dir + "-fetched")
        )
        print("FETCHED AND INTACT" if not problems else f"PROBLEMS: {problems}")
        raise SystemExit(1 if problems else 0)


if __name__ == "__main__":
    main()
