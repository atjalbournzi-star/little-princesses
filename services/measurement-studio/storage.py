# services/measurement-studio/storage.py
# Object Storage Uploader & Dual-Read Resolver for A4 Studio Images
# Policy: Expand -> Dual-Read -> Backfill -> Contract
# Architectural Standards: Strictly <= 220 lines per file

import base64
import hashlib
import os
import re
import urllib.request
from datetime import datetime, timezone

_DATA_URI_RE = re.compile(r'^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$', re.DOTALL)
_EXT_MAP = {
    'image/jpeg': 'jpg',
    'image/jpg': 'jpg',
    'image/png': 'png',
    'image/webp': 'webp',
    'image/gif': 'gif',
}


def get_studio_media_dir() -> str:
    custom = (os.environ.get('STUDIO_MEDIA_DIR') or os.environ.get('LOCAL_MEDIA_DIR') or '').strip()
    if custom:
        return os.path.abspath(custom)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), 'media_store'))


def is_base64_image(value) -> bool:
    return isinstance(value, str) and bool(_DATA_URI_RE.match(value.strip()))


def _decode_data_uri(data_uri: str):
    match = _DATA_URI_RE.match((data_uri or '').strip())
    if not match:
        raise ValueError('Invalid base64 image data URI')
    mime = match.group(1).lower()
    raw = base64.b64decode(match.group(2).strip())
    return mime, _EXT_MAP.get(mime, 'bin'), raw


def _build_key(entity_id: str, raw: bytes, ext: str) -> str:
    safe_id = re.sub(r'[^a-zA-Z0-9_-]', '', str(entity_id or 'session')) or 'session'
    digest = hashlib.sha256(raw).hexdigest()[:12]
    ym = datetime.now(timezone.utc).strftime('%Y%m')
    return f"studio/{ym}/{safe_id}_{digest}.{ext}"


def _upload_supabase(key: str, raw: bytes, mime: str) -> str:
    base_url = (os.environ.get('SUPABASE_URL') or '').rstrip('/')
    api_key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY') or ''
    bucket = os.environ.get('STORAGE_BUCKET') or 'erp-media'
    req = urllib.request.Request(
        f"{base_url}/storage/v1/object/{bucket}/{key}",
        data=raw,
        method='POST',
        headers={
            'Authorization': f'Bearer {api_key}',
            'apikey': api_key,
            'Content-Type': mime,
            'x-upsert': 'true',
        },
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        if resp.status not in (200, 201):
            raise RuntimeError(f'Supabase upload failed: HTTP {resp.status}')
    return f"{base_url}/storage/v1/object/public/{bucket}/{key}"


def _upload_local(key: str, raw: bytes) -> str:
    root = get_studio_media_dir()
    full_path = os.path.normpath(os.path.join(root, key))
    if not full_path.startswith(os.path.normpath(root)):
        raise ValueError('Invalid storage path')
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'wb') as f:
        f.write(raw)
    return f"/api/v1/studio/media/{key}"


def _resolve_provider() -> str:
    explicit = (os.environ.get('STORAGE_PROVIDER') or '').strip().lower()
    if explicit in ('supabase', 'local'):
        return explicit
    if os.environ.get('SUPABASE_URL') and (os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY')):
        return 'supabase'
    return 'local'


def store_studio_image(image_value: str, entity_id: str) -> dict:
    """Uploads base64 A4 session images to Object Storage instead of persisting Base64 in DB."""
    if not is_base64_image(image_value):
        return {'image_url': (str(image_value or '').strip() or None), 'image_storage_path': None}
    mime, ext, raw = _decode_data_uri(image_value)
    key = _build_key(entity_id, raw, ext)
    url = _upload_supabase(key, raw, mime) if _resolve_provider() == 'supabase' else _upload_local(key, raw)
    return {'image_url': url, 'image_storage_path': key}


def apply_dual_read(row: dict) -> dict:
    """Dual-Read: prefers Object Storage image_url, falls back to legacy image_data."""
    if not isinstance(row, dict):
        return row
    url = str(row.get('image_url') or '').strip()
    legacy = str(row.get('image_data') or '').strip()
    row['resolved_image_url'] = url or legacy
    if not url and legacy:
        row['image_url'] = legacy
    return row
