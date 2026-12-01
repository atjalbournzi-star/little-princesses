# erp_core/shared/object_storage.py
# Unified Object Storage Service (Supabase Storage / S3 / Local Dev Fallback)
# Policy: Expand -> Dual-Read -> Backfill -> Contract
# Architectural Standards: Strictly <= 220 lines per file

import base64
import hashlib
import os
import re
import urllib.request
import urllib.error
from datetime import datetime

_DATA_URI_RE = re.compile(r'^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$', re.DOTALL)
_EXT_MAP = {
    'image/jpeg': 'jpg',
    'image/jpg': 'jpg',
    'image/png': 'png',
    'image/webp': 'webp',
    'image/gif': 'gif',
    'image/svg+xml': 'svg',
}


def get_media_root_dir() -> str:
    root = os.environ.get('LOCAL_MEDIA_DIR')
    if root:
        return os.path.abspath(root)
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(base, 'static', 'media_store')


def is_base64_image(value) -> bool:
    if not isinstance(value, str):
        return False
    return bool(_DATA_URI_RE.match(value.strip()))


def _decode_data_uri(data_uri: str):
    match = _DATA_URI_RE.match((data_uri or '').strip())
    if not match:
        raise ValueError('Invalid base64 image data URI')
    mime = match.group(1).lower()
    raw = base64.b64decode(match.group(2).strip())
    ext = _EXT_MAP.get(mime, 'bin')
    return mime, ext, raw


def _build_storage_key(folder: str, entity_id: str, raw: bytes, ext: str) -> str:
    safe_folder = re.sub(r'[^a-zA-Z0-9_-]', '', folder or 'misc') or 'misc'
    safe_id = re.sub(r'[^a-zA-Z0-9_-]', '', str(entity_id or 'item')) or 'item'
    digest = hashlib.sha256(raw).hexdigest()[:12]
    ym = datetime.utcnow().strftime('%Y%m')
    return f"{safe_folder}/{ym}/{safe_id}_{digest}.{ext}"


def _upload_to_supabase(storage_key: str, raw: bytes, mime: str) -> str:
    base_url = (os.environ.get('SUPABASE_URL') or '').rstrip('/')
    api_key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY') or ''
    bucket = os.environ.get('STORAGE_BUCKET') or 'erp-media'
    if not base_url or not api_key:
        raise RuntimeError('Supabase storage credentials not configured in .env')
    endpoint = f"{base_url}/storage/v1/object/{bucket}/{storage_key}"
    req = urllib.request.Request(
        endpoint,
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
            raise RuntimeError(f'Supabase storage upload failed: HTTP {resp.status}')
    return f"{base_url}/storage/v1/object/public/{bucket}/{storage_key}"


def _upload_to_s3(storage_key: str, raw: bytes, mime: str) -> str:
    import boto3  # optional dependency loaded only when S3 provider is active
    bucket = os.environ.get('S3_BUCKET') or os.environ.get('STORAGE_BUCKET') or ''
    endpoint_url = os.environ.get('S3_ENDPOINT') or None
    public_base = (os.environ.get('S3_PUBLIC_BASE_URL') or '').rstrip('/')
    if not bucket:
        raise RuntimeError('S3_BUCKET not configured in .env')
    client = boto3.client(
        's3',
        endpoint_url=endpoint_url,
        aws_access_key_id=os.environ.get('S3_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('S3_SECRET_ACCESS_KEY'),
        region_name=os.environ.get('S3_REGION') or 'auto',
    )
    client.put_object(Bucket=bucket, Key=storage_key, Body=raw, ContentType=mime)
    if public_base:
        return f"{public_base}/{storage_key}"
    return f"s3://{bucket}/{storage_key}"


def _upload_to_local(storage_key: str, raw: bytes) -> str:
    root = get_media_root_dir()
    full_path = os.path.normpath(os.path.join(root, storage_key))
    if not full_path.startswith(os.path.normpath(root)):
        raise ValueError('Invalid storage path')
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'wb') as f:
        f.write(raw)
    return f"/api/v1/media/{storage_key}"


def _resolve_provider() -> str:
    explicit = (os.environ.get('STORAGE_PROVIDER') or '').strip().lower()
    if explicit in ('supabase', 's3', 'local'):
        return explicit
    if os.environ.get('SUPABASE_URL') and (os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY')):
        return 'supabase'
    if os.environ.get('S3_BUCKET') and os.environ.get('S3_ACCESS_KEY_ID'):
        return 's3'
    return 'local'


def upload_base64_image(data_uri: str, folder: str, entity_id: str) -> dict:
    """Uploads a base64 data URI to configured Object Storage; returns {url, storage_path, provider}."""
    if not is_base64_image(data_uri):
        cleaned = str(data_uri or '').strip()
        return {'url': cleaned, 'storage_path': None, 'provider': 'passthrough'}

    mime, ext, raw = _decode_data_uri(data_uri)
    storage_key = _build_storage_key(folder, entity_id, raw, ext)
    provider = _resolve_provider()

    if provider == 'supabase':
        url = _upload_to_supabase(storage_key, raw, mime)
    elif provider == 's3':
        url = _upload_to_s3(storage_key, raw, mime)
    else:
        url = _upload_to_local(storage_key, raw)

    return {'url': url, 'storage_path': storage_key, 'provider': provider}


def resolve_media_url(image_url=None, image_data=None) -> str:
    """Dual-Read resolver: prefers Object Storage URL, gracefully falls back to legacy image_data."""
    url = str(image_url or '').strip()
    if url:
        return url
    legacy = str(image_data or '').strip()
    return legacy
