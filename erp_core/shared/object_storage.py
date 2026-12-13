# erp_core/shared/object_storage.py
# Tenant-Isolated Object Storage Service (Hybrid Local-First / Supabase / S3 / Local)
# Policy: Expand -> Dual-Read -> Backfill -> Contract
# Architectural Standards: Strictly <= 220 lines per file

import base64
import hashlib
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

_DATA_URI_RE = re.compile(r'^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$', re.DOTALL)
_TENANT_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
_EXT_MAP = {'image/jpeg': 'jpg', 'image/jpg': 'jpg', 'image/png': 'png', 'image/webp': 'webp', 'image/gif': 'gif'}
_MIME_BY_EXT = {'jpg': 'image/jpeg', 'jpeg': 'image/jpeg', 'png': 'image/png', 'webp': 'image/webp', 'gif': 'image/gif'}
MAX_BASE64_IMAGE_BYTES = 10 * 1024 * 1024
_STORAGE_AR_ERR = 'تعذر رفع الصورة إلى خدمة التخزين السحابي لم يتم حفظ سجل ناقص  يرجى إعادة المحاولة'


class StorageUploadError(RuntimeError):
    def __init__(self, message: str = _STORAGE_AR_ERR, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


def get_media_root_dir() -> str:
    root = (os.environ.get('LOCAL_MEDIA_DIR') or '').strip()
    if root:
        return os.path.abspath(root)
    base = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    return os.path.join(base, 'storage')


def resolve_storage_tenant_id(tenant_id=None) -> str:
    """Resolves canonical tenant_id without importing services (preserves erp_core DAG)."""
    tid = str(tenant_id or '').strip()
    if not tid:
        try:
            from flask import g, has_request_context
            if has_request_context():
                tid = str(getattr(g, 'tenant_id', None) or '').strip()
            else:
                tid = (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip()
        except Exception:
            tid = (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip()
    if not tid or tid.lower() == 'default' or not _TENANT_RE.match(tid):
        raise ValueError('Valid tenant_id is required for isolated object storage')
    return tid


def is_base64_image(value) -> bool:
    return isinstance(value, str) and bool(_DATA_URI_RE.match(value.strip()))


def _is_valid_magic(raw: bytes, ext: str) -> bool:
    if not raw or len(raw) < 12:
        return False
    if ext == 'png':
        return raw.startswith(b'\x89PNG\r\n\x1a\n')
    if ext == 'jpg':
        return raw.startswith(b'\xff\xd8\xff')
    if ext == 'webp':
        return raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'
    if ext == 'gif':
        return raw.startswith((b'GIF87a', b'GIF89a'))
    return False


def _decode_data_uri(data_uri: str):
    match = _DATA_URI_RE.match((data_uri or '').strip())
    if not match:
        raise ValueError('Invalid base64 image data URI')
    mime = match.group(1).lower()
    ext = _EXT_MAP.get(mime)
    if not ext:
        raise ValueError(f'Unsupported image MIME type: {mime}')
    raw = base64.b64decode(match.group(2).strip())
    if len(raw) > MAX_BASE64_IMAGE_BYTES:
        raise ValueError('Image exceeds maximum allowed size (10MB)')
    if not _is_valid_magic(raw, ext):
        raise ValueError('Image payload failed Magic Bytes validation')
    return mime, ext, raw


def _build_storage_key(folder: str, entity_id: str, raw: bytes, ext: str, tenant_id=None) -> str:
    tid = resolve_storage_tenant_id(tenant_id)
    safe_folder = re.sub(r'[^a-zA-Z0-9_-]', '', folder or 'misc') or 'misc'
    safe_id = re.sub(r'[^a-zA-Z0-9_-]', '', str(entity_id or 'item')) or 'item'
    digest = hashlib.sha256(raw).hexdigest()[:12]
    ym = datetime.now(timezone.utc).strftime('%Y%m')
    return f"{tid}/{safe_folder}/{ym}/{safe_id}_{digest}.{ext}"


def resolve_safe_local_path(storage_key: str, expected_tenant_id: str = None) -> str:
    """Enforces commonpath containment and optional tenant prefix ownership."""
    key = str(storage_key or '').replace('\\', '/').lstrip('/')
    if not key or '..' in key.split('/') or '\x00' in key:
        raise ValueError('Invalid storage key (path traversal rejected)')
    if expected_tenant_id:
        tid = resolve_storage_tenant_id(expected_tenant_id)
        if not key.startswith(f"{tid}/"):
            raise PermissionError('Cross-tenant storage access denied')
    root = os.path.realpath(get_media_root_dir())
    full_path = os.path.realpath(os.path.join(root, *key.split('/')))
    if os.path.commonpath([root, full_path]) != root:
        raise ValueError('Invalid storage path')
    return full_path


def _upload_to_supabase(storage_key: str, raw: bytes, mime: str) -> str:
    base_url = (os.environ.get('SUPABASE_URL') or '').rstrip('/')
    api_key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY') or ''
    bucket = os.environ.get('STORAGE_BUCKET') or 'erp-media'
    if not base_url or not api_key:
        raise RuntimeError('Supabase storage credentials not configured in .env')
    endpoint = f"{base_url}/storage/v1/object/{bucket}/{storage_key}"
    req = urllib.request.Request(
        endpoint, data=raw, method='POST',
        headers={'Authorization': f'Bearer {api_key}', 'apikey': api_key, 'Content-Type': mime, 'x-upsert': 'true'},
    )
    try:
        if not req.full_url.lower().startswith(('http://', 'https://')):
            raise StorageUploadError(_STORAGE_AR_ERR, 400)
        with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310
            if resp.status not in (200, 201):
                raise StorageUploadError(_STORAGE_AR_ERR, 502)
    except StorageUploadError:
        raise
    except urllib.error.HTTPError as exc:
        raise StorageUploadError(_STORAGE_AR_ERR, 503 if exc.code in (429, 503, 504) else 502) from exc
    except Exception as exc:
        raise StorageUploadError(_STORAGE_AR_ERR, 503) from exc
    return f"{base_url}/storage/v1/object/public/{bucket}/{storage_key}"


def _upload_to_s3(storage_key: str, raw: bytes, mime: str) -> str:
    import boto3
    bucket = os.environ.get('S3_BUCKET') or os.environ.get('STORAGE_BUCKET') or ''
    public_base = (os.environ.get('S3_PUBLIC_BASE_URL') or '').rstrip('/')
    if not bucket:
        raise RuntimeError('S3_BUCKET not configured in .env')
    client = boto3.client(
        's3', endpoint_url=os.environ.get('S3_ENDPOINT') or None,
        aws_access_key_id=os.environ.get('S3_ACCESS_KEY_ID'),
        aws_secret_access_key=os.environ.get('S3_SECRET_ACCESS_KEY'),
        region_name=os.environ.get('S3_REGION') or 'auto',
    )
    try:
        client.put_object(Bucket=bucket, Key=storage_key, Body=raw, ContentType=mime)
    except Exception as exc:
        raise StorageUploadError(_STORAGE_AR_ERR, 503) from exc
    return f"{public_base}/{storage_key}" if public_base else f"s3://{bucket}/{storage_key}"


def _upload_to_local(storage_key: str, raw: bytes) -> str:
    full_path = resolve_safe_local_path(storage_key)
    os.makedirs(os.path.dirname(full_path), exist_ok=True)
    with open(full_path, 'wb') as f:
        f.write(raw)
    return f"/api/v1/media/{storage_key}"


def resolve_remote_provider() -> str:
    if os.environ.get('SUPABASE_URL') and (os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY')):
        return 'supabase'
    if os.environ.get('S3_BUCKET') and os.environ.get('S3_ACCESS_KEY_ID'):
        return 's3'
    return ''


def _resolve_provider() -> str:
    explicit = (os.environ.get('STORAGE_PROVIDER') or '').strip().lower()
    if explicit in ('hybrid', 'local_first'):
        return 'hybrid'
    if explicit in ('supabase', 's3', 'local'):
        return explicit
    return resolve_remote_provider() or 'local'


def upload_base64_image(data_uri: str, folder: str, entity_id: str, tenant_id=None) -> dict:
    """Uploads base64 image into tenant-isolated storage/{tenant_id}/{folder}/..."""
    if not is_base64_image(data_uri):
        return {'url': str(data_uri or '').strip(), 'storage_path': None, 'provider': 'passthrough'}
    mime, ext, raw = _decode_data_uri(data_uri)
    storage_key = _build_storage_key(folder, entity_id, raw, ext, tenant_id=tenant_id)
    provider = _resolve_provider()
    if provider == 'hybrid':
        url = _upload_to_local(storage_key, raw)
        return {'url': url, 'storage_path': storage_key, 'provider': 'hybrid', 'sync_pending': True}
    if provider == 'supabase':
        url = _upload_to_supabase(storage_key, raw, mime)
    elif provider == 's3':
        url = _upload_to_s3(storage_key, raw, mime)
    else:
        url = _upload_to_local(storage_key, raw)
    return {'url': url, 'storage_path': storage_key, 'provider': provider, 'sync_pending': False}


def push_local_file_to_remote(storage_key: str, tenant_id=None) -> dict:
    """Uploads an already-saved local media file to Supabase/S3 when connectivity is available."""
    full_path = resolve_safe_local_path(storage_key, expected_tenant_id=tenant_id)
    if not os.path.isfile(full_path):
        raise FileNotFoundError(f'Local media file not found: {storage_key}')
    remote = resolve_remote_provider()
    if not remote:
        return {'uploaded': False, 'reason': 'no_remote_provider', 'storage_path': storage_key}
    ext = os.path.splitext(full_path)[1].lstrip('.').lower()
    mime = _MIME_BY_EXT.get(ext, 'application/octet-stream')
    with open(full_path, 'rb') as f:
        raw = f.read()
    remote_url = _upload_to_supabase(storage_key, raw, mime) if remote == 'supabase' else _upload_to_s3(storage_key, raw, mime)
    return {'uploaded': True, 'provider': remote, 'url': remote_url, 'storage_path': storage_key}


def resolve_media_url(image_url=None, image_data=None) -> str:
    """Dual-Read resolver: prefers Object Storage URL, gracefully falls back to legacy image_data."""
    url = str(image_url or '').strip()
    return url if url else str(image_data or '').strip()
