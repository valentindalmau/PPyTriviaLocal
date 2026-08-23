"""Importa un manifiesto JSON de artículos sin incluir el corpus en el repositorio.

Uso: python scripts/import_dictionary.py --manifest manifest.json --output report.json
El manifiesto contiene {"edition": "23", "release": "23.0-2014", "entries": [...]};
cada entrada puede incluir sus acepciones o una ruta de respuesta cruda cacheada.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any


def checksum(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description="Audita/importa un manifiesto de diccionario local")
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=Path("data/dictionary-import-report.json"))
    parser.add_argument("--checkpoint", type=Path, default=Path("data/dictionary-checkpoint.json"))
    args = parser.parse_args()
    manifest = load_json(args.manifest)
    entries = manifest.get("entries", [])
    checkpoint = load_json(args.checkpoint) if args.checkpoint.exists() else {"processed": {}}
    processed = checkpoint.setdefault("processed", {})
    errors: list[dict[str, Any]] = []
    senses = 0
    for index, entry in enumerate(entries):
        key = str(entry.get("external_id") or f"{entry.get('lemma', '')}:{entry.get('homograph_number', '')}")
        if key in processed and processed[key].get("status") == "ok":
            senses += int(processed[key].get("senses", 0))
            continue
        found_senses = entry.get("senses", [])
        if not entry.get("lemma") or not found_senses:
            error = {"key": key, "index": index, "error": "missing_lemma_or_senses"}
            errors.append(error); processed[key] = {"status": "error", **error}
            continue
        value = {"status": "ok", "index": index, "senses": len(found_senses), "checksum": checksum(entry)}
        processed[key] = value; senses += len(found_senses)
        if index % 100 == 0:
            args.checkpoint.parent.mkdir(parents=True, exist_ok=True)
            args.checkpoint.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2), encoding="utf-8")
    actual = len([item for item in processed.values() if item.get("status") == "ok"])
    report = {"provider": manifest.get("provider", "json"), "edition": manifest.get("edition"), "release": manifest.get("release"), "expected_entries": manifest.get("expected_entries", len(entries)), "actual_entries": actual, "actual_senses": senses, "errors": errors, "complete": actual == manifest.get("expected_entries", len(entries)) and not errors, "content_hash": checksum(processed)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    args.checkpoint.write_text(json.dumps(checkpoint, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False))
    return 0 if not errors else 2


if __name__ == "__main__":
    raise SystemExit(main())
