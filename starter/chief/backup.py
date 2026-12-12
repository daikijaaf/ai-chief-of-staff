"""Backup / restore / verify for the register (stdlib only).

A backup is a zip holding a consistent SQLite snapshot (taken through
the sqlite3 backup API, so a live register with a hot journal backs
up cleanly), any extra files the operator names (schedule config,
inbox), and a manifest.json with a SHA-256 and size per member plus
the snapshot's integrity result and table counts. A ``.sha256``
sidecar covers the archive itself.

Verify recomputes every checksum, rejects unlisted or unsafe members,
and runs PRAGMA integrity_check on the snapshot. Restore verifies
first, refuses to overwrite an existing register without force, keeps
a pre-restore copy when it does overwrite, and swaps the new register
in with os.replace so a crash mid-restore cannot leave a torn file.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

FORMAT = "chief-backup/1"
DB_MEMBER = "chief.db"
MANIFEST_MEMBER = "manifest.json"
MAX_MEMBER_BYTES = 2_000_000_000


def _sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _snapshot_db(db_path, dest_path):
    """Consistent copy via the backup API; returns integrity + counts."""
    source = sqlite3.connect(
        f"{Path(db_path).resolve().as_uri()}?mode=ro", uri=True)
    try:
        dest = sqlite3.connect(dest_path)
        try:
            source.backup(dest)
            integrity = dest.execute(
                "PRAGMA integrity_check").fetchone()[0]
            tables = {}
            for (name,) in dest.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name NOT LIKE 'sqlite_%' ORDER BY name"):
                tables[name] = dest.execute(
                    f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
        finally:
            dest.close()
    finally:
        source.close()
    return integrity, tables


def _check_db_bytes(data):
    """integrity_check + required-table probe on snapshot bytes."""
    with tempfile.TemporaryDirectory() as tmp:
        probe = Path(tmp) / "probe.db"
        probe.write_bytes(data)
        conn = sqlite3.connect(
            f"{probe.resolve().as_uri()}?mode=ro", uri=True)
        try:
            integrity = conn.execute(
                "PRAGMA integrity_check").fetchone()[0]
            tables = {row[0] for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.DatabaseError as exc:
            return f"malformed: {exc}", set()
        finally:
            conn.close()
    return integrity, tables


def _include_members(include):
    """Yield (arcname, path) for extra files/dirs. Symlinks are
    skipped, never followed out of the named tree."""
    members, skipped = [], []
    for index, raw in enumerate(include or ()):
        root = Path(raw)
        if not root.exists():
            raise ValueError(f"include path does not exist: {raw}")
        prefix = f"files/{index}-{root.name}"
        if root.is_file() and not root.is_symlink():
            members.append((prefix, root))
            continue
        for path in sorted(root.rglob("*")):
            if path.is_symlink():
                skipped.append(str(path))
            elif path.is_file():
                members.append(
                    (f"{prefix}/{path.relative_to(root).as_posix()}", path))
    return members, skipped


def create_backup(db_path, out_path, include=(), now=None):
    """Write a backup archive; returns the manifest dict plus
    archive path and archive SHA-256. If out_path is a directory (or
    has no .zip suffix) a timestamped name is generated inside it."""
    db_path = Path(db_path)
    if not db_path.exists():
        raise ValueError(f"register does not exist: {db_path}")
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    out_path = Path(out_path)
    if out_path.is_dir() or out_path.suffix.lower() != ".zip":
        out_path.mkdir(parents=True, exist_ok=True)
        out_path = out_path / (
            "chief-backup-" + now.strftime("%Y%m%d%H%M%S") + ".zip")
    else:
        out_path.parent.mkdir(parents=True, exist_ok=True)
    extras, skipped = _include_members(include)
    with tempfile.TemporaryDirectory() as tmp:
        snapshot = Path(tmp) / DB_MEMBER
        integrity, tables = _snapshot_db(db_path, snapshot)
        if integrity != "ok":
            raise ValueError(
                f"register integrity_check failed: {integrity}; "
                "backup refused rather than archiving corruption")
        payloads = [(DB_MEMBER, snapshot)] + extras
        manifest = {
            "format": FORMAT,
            "created_at": now.strftime("%Y-%m-%dT%H:%M:%S"),
            "source_db": db_path.name,
            "db_integrity": integrity,
            "tables": tables,
            "skipped_symlinks": skipped,
            "files": [{"arcname": arcname,
                       "sha256": _sha256_file(path),
                       "size": path.stat().st_size}
                      for arcname, path in payloads],
        }
        tmp_archive = Path(tmp) / "archive.zip"
        with zipfile.ZipFile(tmp_archive, "w",
                             zipfile.ZIP_DEFLATED) as archive:
            for arcname, path in payloads:
                archive.write(path, arcname)
            archive.writestr(MANIFEST_MEMBER,
                             json.dumps(manifest, indent=2))
        shutil.move(str(tmp_archive), str(out_path))
    archive_sha = _sha256_file(out_path)
    Path(str(out_path) + ".sha256").write_text(
        f"{archive_sha}  {out_path.name}\n", encoding="utf-8")
    return {**manifest, "archive": str(out_path),
            "archive_sha256": archive_sha}


def _unsafe_arcname(name):
    parts = Path(name).parts
    return (name.startswith("/") or ".." in parts or "\\" in name
            or not parts)


def verify_backup(archive_path):
    """Recompute everything. Returns {ok, errors, manifest, ...};
    ok is True only when every check passes."""
    archive_path = Path(archive_path)
    errors = []
    result = {"ok": False, "errors": errors, "archive": str(archive_path),
              "manifest": None, "sidecar_ok": None}
    if not archive_path.exists():
        errors.append(f"archive does not exist: {archive_path}")
        return result
    result["archive_sha256"] = _sha256_file(archive_path)
    sidecar = Path(str(archive_path) + ".sha256")
    if sidecar.exists():
        recorded = sidecar.read_text(encoding="utf-8").split()
        result["sidecar_ok"] = bool(
            recorded and recorded[0] == result["archive_sha256"])
        if not result["sidecar_ok"]:
            errors.append("sidecar .sha256 does not match the archive")
    try:
        archive = zipfile.ZipFile(archive_path)
    except zipfile.BadZipFile as exc:
        errors.append(f"not a zip archive: {exc}")
        return result
    with archive:
        names = archive.namelist()
        for name in names:
            if _unsafe_arcname(name):
                errors.append(f"unsafe member name: {name}")
        if MANIFEST_MEMBER not in names:
            errors.append("manifest.json missing")
            return result
        if archive.getinfo(MANIFEST_MEMBER).file_size > 10_000_000:
            errors.append("manifest.json over size cap")
            return result
        try:
            manifest = json.loads(archive.read(MANIFEST_MEMBER))
        except (ValueError, KeyError) as exc:
            errors.append(f"manifest unreadable: {exc}")
            return result
        result["manifest"] = manifest
        if manifest.get("format") != FORMAT:
            errors.append(f"unknown backup format: {manifest.get('format')}")
        listed = {}
        for entry in manifest.get("files", []):
            listed[entry.get("arcname")] = entry
        for name in names:
            if name != MANIFEST_MEMBER and name not in listed:
                errors.append(f"member not listed in manifest: {name}")
        for arcname, entry in listed.items():
            if arcname not in names:
                errors.append(f"manifest member missing from archive: {arcname}")
                continue
            info = archive.getinfo(arcname)
            if info.file_size > MAX_MEMBER_BYTES:
                errors.append(f"member over size cap: {arcname}")
                continue
            data = archive.read(arcname)
            if len(data) != entry.get("size"):
                errors.append(f"size mismatch: {arcname}")
            if _sha256_bytes(data) != entry.get("sha256"):
                errors.append(f"sha256 mismatch: {arcname}")
            if arcname == DB_MEMBER:
                integrity, tables = _check_db_bytes(data)
                result["db_integrity"] = integrity
                if integrity != "ok":
                    errors.append(
                        f"snapshot integrity_check failed: {integrity}")
                if "items" not in tables:
                    errors.append("snapshot has no items table; "
                                  "not a chief register")
        if DB_MEMBER not in listed:
            errors.append(f"{DB_MEMBER} not listed in manifest")
    result["ok"] = not errors
    return result


def restore_backup(archive_path, db_path, extract_dir=None, force=False,
                   keep_pre_restore=True, now=None):
    """Verify, then restore. Refuses to overwrite an existing register
    unless force; the replaced register is kept beside it as
    ``<db>.pre-restore-<timestamp>`` unless keep_pre_restore=False.
    Extra files extract only when extract_dir is given, and existing
    files there are likewise protected without force."""
    verdict = verify_backup(archive_path)
    if not verdict["ok"]:
        raise ValueError("backup verification failed: "
                         + "; ".join(verdict["errors"]))
    db_path = Path(db_path)
    if db_path.exists() and not force:
        raise FileExistsError(
            f"{db_path} exists; pass force=True (--force) to replace it")
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    extracted = []
    with zipfile.ZipFile(archive_path) as archive:
        db_bytes = archive.read(DB_MEMBER)
        extras = [name for name in archive.namelist()
                  if name.startswith("files/")]
        if extract_dir is not None:
            extract_root = Path(extract_dir).resolve()
            # Resolve and check every destination before writing any,
            # so a refusal cannot leave a half-extracted tree.
            destinations = []
            for name in extras:
                dest = (extract_root / name[len("files/"):]).resolve()
                if extract_root not in dest.parents:
                    raise ValueError(f"unsafe extract path: {name}")
                if dest.exists() and not force:
                    raise FileExistsError(
                        f"{dest} exists; pass force=True (--force)")
                destinations.append((name, dest))
            for name, dest in destinations:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(archive.read(name))
                extracted.append(str(dest))
    integrity, _tables = _check_db_bytes(db_bytes)
    if integrity != "ok":
        raise ValueError(f"snapshot integrity_check failed: {integrity}")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    pre_restore = None
    fd, tmp_name = tempfile.mkstemp(dir=db_path.parent,
                                    prefix=db_path.name + ".restore-")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(db_bytes)
        if db_path.exists() and keep_pre_restore:
            pre_restore = db_path.with_name(
                db_path.name + ".pre-restore-"
                + now.strftime("%Y%m%d%H%M%S"))
            os.replace(db_path, pre_restore)
        os.replace(tmp_name, db_path)
    finally:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
    return {"restored_db": str(db_path),
            "pre_restore_copy": str(pre_restore) if pre_restore else None,
            "extracted_files": extracted,
            "manifest_created_at":
                (verdict["manifest"] or {}).get("created_at")}
