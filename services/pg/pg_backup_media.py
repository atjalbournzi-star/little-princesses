# services/pg/pg_backup_media.py
# Tenant-Isolated Media Archival, SHA-256 Verification, and Atomic Disk Restore (DR-C2)
# Architectural Standards: Strictly <= 220 lines per file

import hashlib
import os
import shutil
import tempfile
import zlib
from erp_core.shared.object_storage import get_media_root_dir
from services.security.tenant_context import is_valid_tenant_id


def compute_payload_sig(tenant_id: str, crc_hex: str, sha_hex: str) -> str:
    raw = f"LP_ERP_TENANT_BACKUP|{tenant_id}|{crc_hex}|{sha_hex}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def compute_envelope_sig(tenant_id: str, crc_hex: str, sha_hex: str) -> str:
    raw = f"{tenant_id}:{crc_hex}:{sha_hex}".encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _safe_rel_media_path(rel_path: str) -> str:
    norm = str(rel_path or "").replace("\\", "/").strip("/")
    parts = [p for p in norm.split("/") if p]
    if not parts or ".." in parts or "." in parts or "\x00" in norm:
        raise ValueError(f"Unsafe media path rejected: {rel_path!r}")
    return "/".join(parts)


def resolve_tenant_media_dir(tenant_id: str, media_root: str = None) -> str:
    tid = str(tenant_id or "").strip()
    if not is_valid_tenant_id(tid):
        raise ValueError("Valid tenant_id is required for media backup operations")
    root = os.path.realpath((media_root or "").strip() or get_media_root_dir())
    tdir = os.path.realpath(os.path.join(root, tid))
    if os.path.commonpath([root, tdir]) != root:
        raise ValueError("Invalid tenant media directory")
    return tdir


def collect_tenant_media(tenant_id: str, media_root: str = None):
    """Collects all files under storage/{tenant_id}/ with deterministic SHA-256 & CRC32 metadata."""
    tdir = resolve_tenant_media_dir(tenant_id, media_root=media_root)
    media_bytes, entries = {}, []
    if not os.path.isdir(tdir):
        return media_bytes, entries

    rel_paths = []
    for dirpath, _dirnames, filenames in os.walk(tdir):
        for fname in filenames:
            full = os.path.realpath(os.path.join(dirpath, fname))
            if os.path.commonpath([tdir, full]) != tdir or not os.path.isfile(full):
                continue
            rel = _safe_rel_media_path(os.path.relpath(full, tdir))
            rel_paths.append((rel, full))

    for rel, full in sorted(rel_paths, key=lambda x: x[0]):
        with open(full, "rb") as fh:
            raw = fh.read()
        sha_hex = hashlib.sha256(raw).hexdigest()
        crc_hex = f"{(zlib.crc32(raw) & 0xFFFFFFFF):08x}"
        media_bytes[rel] = raw
        entries.append({"path": rel, "sha256": sha_hex, "crc32": crc_hex, "size_bytes": len(raw)})
    return media_bytes, entries


def fold_media_into_hashes(media_bytes: dict, crc_val: int, sha_hasher):
    """Binds tenant media files into the canonical payload CRC32 + SHA-256 signature."""
    for rel in sorted((media_bytes or {}).keys()):
        b_key = f"media/{rel}".encode("utf-8")
        raw = media_bytes[rel]
        crc_val = zlib.crc32(b_key, crc_val)
        crc_val = zlib.crc32(raw, crc_val)
        sha_hasher.update(b_key)
        sha_hasher.update(raw)
    return crc_val


def verify_media_in_zip(zf, manifest: dict, names: set, crc_val: int, sha_hasher):
    """Verifies all manifest media entries, rejects unlisted media members, and folds into payload hashes."""
    media_entries = manifest.get("media_files") or []
    zip_media = {n for n in names if n.startswith("media/") and not n.endswith("/")}
    expected_members = set()
    by_path = {}
    for entry in media_entries:
        if not isinstance(entry, dict) or not entry.get("path"):
            return False, "فهرس ملفات المرفقات غير صالح داخل manifest.json", 0, crc_val
        try:
            rel = _safe_rel_media_path(entry["path"])
        except ValueError:
            return False, f"رفض أمني: مسار مرفق غير آمن داخل الأرشيف ({entry.get('path')})", 0, crc_val
        member = f"media/{rel}"
        expected_members.add(member)
        by_path[rel] = entry

    if zip_media != expected_members:
        return False, "تعارض في قائمة ملفات المرفقات (media/) بين الأرشيف والفهرس", 0, crc_val

    for rel in sorted(by_path.keys()):
        entry = by_path[rel]
        member = f"media/{rel}"
        raw = zf.read(member)
        calc_sha = hashlib.sha256(raw).hexdigest()
        calc_crc = f"{(zlib.crc32(raw) & 0xFFFFFFFF):08x}"
        if len(raw) != int(entry.get("size_bytes", -1)) or calc_sha != str(entry.get("sha256") or "").lower():
            return False, f"تلف أو تلاعب في ملف المرفق [{rel}] (تعارض SHA-256)", 0, crc_val
        if entry.get("crc32") and calc_crc != str(entry.get("crc32")).lower():
            return False, f"تعارض بصمة CRC32 لملف المرفق [{rel}]", 0, crc_val
        b_key = member.encode("utf-8")
        crc_val = zlib.crc32(b_key, crc_val)
        crc_val = zlib.crc32(raw, crc_val)
        sha_hasher.update(b_key)
        sha_hasher.update(raw)

    return True, "OK", len(by_path), crc_val


def restore_tenant_media(zf, manifest: dict, tenant_id: str, media_root: str = None, wipe_existing: bool = True) -> dict:
    """Restores verified tenant media files atomically into storage/{tenant_id}/."""
    tdir = resolve_tenant_media_dir(tenant_id, media_root=media_root)
    parent = os.path.dirname(tdir)
    os.makedirs(parent, exist_ok=True)
    media_entries = manifest.get("media_files") or []
    stage_dir = tempfile.mkdtemp(prefix=f".restore_{tenant_id}_", dir=parent)
    restored_bytes = 0
    try:
        for entry in media_entries:
            rel = _safe_rel_media_path(entry["path"])
            raw = zf.read(f"media/{rel}")
            if hashlib.sha256(raw).hexdigest() != str(entry.get("sha256") or "").lower():
                raise ValueError(f"Media SHA-256 mismatch during restore: {rel}")
            dest = os.path.realpath(os.path.join(stage_dir, *rel.split("/")))
            if os.path.commonpath([stage_dir, dest]) != stage_dir:
                raise ValueError(f"Unsafe staged media path: {rel}")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "wb") as fh:
                fh.write(raw)
            restored_bytes += len(raw)

        if wipe_existing and os.path.exists(tdir):
            shutil.rmtree(tdir)
        os.makedirs(tdir, exist_ok=True)
        for dirpath, _dirnames, filenames in os.walk(stage_dir):
            for fname in filenames:
                src = os.path.join(dirpath, fname)
                rel = os.path.relpath(src, stage_dir)
                dst = os.path.realpath(os.path.join(tdir, rel))
                if os.path.commonpath([tdir, dst]) != tdir:
                    raise ValueError("Unsafe final media destination")
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
        return {"restored_media": len(media_entries), "restored_media_bytes": restored_bytes}
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)
