"""Refresh official snapshots and publish only meaningful changes."""
import gzip
import json
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from dotenv import load_dotenv

from .es_sync import sync_es
from .falabr_public import sync_falabr_public
from .municipal_services import sync_municipal
from .public_services import sync_services
from .reported_problems import sync_reported_problems
from .sync import _atomic_json, run_sync

VOLATILE = {
    "fetched_at", "last_synced", "checked_at", "started_at", "finished_at",
    "last_successful_sync", "sha256", "snapshot_sha256", "bytes",
}


def comparable(value):
    if isinstance(value, list):
        return [comparable(item) for item in value]
    if isinstance(value, dict):
        return {
            key: comparable(item)
            for key, item in value.items()
            if key not in VOLATILE
            and not (key == "last_activity_at" and value.get("first_reported_at", False) is None)
        }
    return value


def content(path):
    raw = path.read_bytes()
    if path.suffix == ".gz":
        raw = gzip.decompress(raw)
    value = json.loads(raw.decode("utf-8-sig"))
    if path.name == "ingestion-manifest.json":
        value.pop("id", None)
    return comparable(value)


def refresh(output=Path("data/official")):
    output = Path(output)

    def complaints(directory):
        return sync_reported_problems(directory / "reported-problems-es.json.gz")

    failed = False
    status = {}
    for collector in (run_sync, sync_services, sync_municipal, sync_es, complaints, sync_falabr_public):
        with TemporaryDirectory() as tmp:
            staging = Path(tmp) / "official"
            shutil.copytree(output, staging)
            try:
                result = collector(staging)
                errors = result.get("errors", [])
                failed |= bool(errors)
                status[collector.__name__] = "partial" if errors else "available"
                for error in errors:
                    source = error.get("source") or error.get("job") or collector.__name__
                    detail = error.get("status_code") or error.get("error_type") or "falha de coleta"
                    print(f"{source} {error.get('municipality_code', '')}: {detail}", flush=True)
                for warning in result.get("warnings", []):
                    print(f"{warning['job']}: atualização indisponível nesta coleta", flush=True)
                files = sorted(staging.glob("*.json*"))
                changed = []
                for file in files:
                    previous = output / file.name
                    if not previous.exists() or (
                        file.read_bytes() != previous.read_bytes()
                        and content(file) != content(previous)
                    ):
                        changed.append(file)
                if changed:
                    # Keep each collector's manifests and their referenced hashes together.
                    for file in files:
                        previous = output / file.name
                        if not previous.exists() or file.read_bytes() != previous.read_bytes():
                            shutil.copyfile(file, previous)
                print(f"{collector.__name__}: {len(changed)} arquivos com mudanças de conteúdo", flush=True)
            except Exception as exc:
                failed = True
                status[collector.__name__] = "failed"
                print(f"{collector.__name__}: {type(exc).__name__}; cópia anterior preservada", flush=True)
    _atomic_json(output, "refresh-status.json", status)
    return int(failed)


if __name__ == "__main__":
    load_dotenv()
    raise SystemExit(refresh())
