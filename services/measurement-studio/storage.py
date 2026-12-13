# services/measurement-studio/storage.py
# Tenant-Isolated Object Storage Uploader & Dual-Read Resolver for A4 Studio Images
# Architectural Standards: Strictly <= 220 lines per file

import base64
import hashlib
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from flask import g, has_request_context

_DATA_URI_RE = re.compile(r'^data:(image/[a-zA-Z0-9.+-]+);base64,(.+)$', re.DOTALL)
_TENANT_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$')
_STUDIO_MIME_SPECS = {
    'image/jpeg': ('jpg', (b'\xff\xd8\xff',)),
    'image/jpg': ('jpg', (b'\xff\xd8\xff',)),
    'image/png': ('png', (b'\x89PNG\r\n\x1a\n',)),
    'image/gif': ('gif', (b'GIF87a', b'GIF89a')),
    'image/webp': ('webp', (b'RIFF',)),
}
MAX_STUDIO_IMAGE_BYTES = 10 * 1024 * 1024
_STUDIO_STORAGE_ERR = 'تعذر رفع صورة القياس إلى خدمة التخزين السحابي لم يتم حفظ جلسة ناقصة  يرجى إعادة المحاولة'


class StudioStorageError(RuntimeError):
    def __init__(self, message: str = _STUDIO_STORAGE_ERR, status_code: int = 503):
        super().__init__(message)
        self.status_code = status_code


def get_studio_media_dir() -> str:
    custom = (os.environ.get('STUDIO_MEDIA_DIR') or os.environ.get('LOCAL_MEDIA_DIR') or '').strip()
    if custom:
        return str(Path(custom).resolve())
    return str((Path(__file__).resolve().parents[2] / 'storage').resolve())


def resolve_studio_tenant_id(tenant_id=None) -> str:
    candidate = str(tenant_id or '').strip()
    if not candidate:
        candidate = (
            str(getattr(g, 'tenant_id', None) or '').strip()
            if has_request_context()
            else (os.environ.get('DEFAULT_TENANT_ID') or 'TENANT-01').strip()
        )
    if not candidate or candidate.lower() == 'default' or not _TENANT_RE.match(candidate):
        raise ValueError('Valid tenant_id is required for studio media storage')
    return candidate


def is_base64_image(value) -> bool:
    return isinstance(value, str) and bool(_DATA_URI_RE.match(value.strip()))


def _decode_and_verify_studio_image(data_uri: str):
    match = _DATA_URI_RE.match((data_uri or '').strip())
    if not match:
        raise ValueError('Invalid base64 image data URI')
    mime = match.group(1).lower()
    spec = _STUDIO_MIME_SPECS.get(mime)
    if not spec:
        raise ValueError(f'Unsupported studio image MIME: {mime}')
    ext, prefixes = spec
    raw = base64.b64decode(match.group(2).strip())
    if len(raw) < 12 or len(raw) > MAX_STUDIO_IMAGE_BYTES:
        raise ValueError('Studio image size out of bounds')
    valid_sig = raw.startswith(prefixes) and (ext != 'webp' or raw[8:12] == b'WEBP')
    if not valid_sig:
        raise ValueError('Studio image failed Magic Bytes check')
    return mime, ext, raw


def resolve_safe_studio_path(storage_key: str, expected_tenant_id: str = None) -> str:
    normalized = str(storage_key or '').replace('\\', '/').lstrip('/')
    segments = [seg for seg in normalized.split('/') if seg]
    if not segments or '..' in segments or '\x00' in normalized:
        raise ValueError('Invalid studio storage key')
    if expected_tenant_id:
        owner_tid = resolve_studio_tenant_id(expected_tenant_id)
        if segments[0] != owner_tid:
            raise PermissionError('Cross-tenant studio media access denied')
    root_path = Path(get_studio_media_dir()).resolve()
    target_path = root_path.joinpath(*segments).resolve()
    if not target_path.is_relative_to(root_path):
        raise ValueError('Invalid studio storage path')
    return str(target_path)


def _upload_supabase(key: str, raw: bytes, mime: str) -> str:
    base_url = (os.environ.get('SUPABASE_URL') or '').rstrip('/')
    api_key = os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY') or ''
    bucket = os.environ.get('STORAGE_BUCKET') or 'erp-media'
    req = urllib.request.Request(
        f"{base_url}/storage/v1/object/{bucket}/{key}", data=raw, method='POST',
        headers={'Authorization': f'Bearer {api_key}', 'apikey': api_key, 'Content-Type': mime, 'x-upsert': 'true'},
    )
    try:
        if not req.full_url.lower().startswith(('http://', 'https://')): raise StudioStorageError(_STUDIO_STORAGE_ERR, 400)
        with urllib.request.urlopen(req, timeout=15) as resp:  # nosec B310
            if resp.status not in (200, 201):
                raise StudioStorageError(_STUDIO_STORAGE_ERR, 502)
    except StudioStorageError:
        raise
    except urllib.error.HTTPError as exc:
        raise StudioStorageError(_STUDIO_STORAGE_ERR, 503 if exc.code in (429, 503, 504) else 502) from exc
    except Exception as exc:
        raise StudioStorageError(_STUDIO_STORAGE_ERR, 503) from exc
    return f"{base_url}/storage/v1/object/public/{bucket}/{key}"


def _upload_s3(key: str, raw: bytes, mime: str) -> str:
    import boto3
    bucket = os.environ.get('S3_BUCKET') or os.environ.get('STORAGE_BUCKET') or ''
    public_base = (os.environ.get('S3_PUBLIC_BASE_URL') or '').rstrip('/')
    if not bucket:
        raise StudioStorageError(_STUDIO_STORAGE_ERR, 503)
    try:
        client = boto3.client(
            's3', endpoint_url=os.environ.get('S3_ENDPOINT') or None,
            aws_access_key_id=os.environ.get('S3_ACCESS_KEY_ID'),
            aws_secret_access_key=os.environ.get('S3_SECRET_ACCESS_KEY'),
            region_name=os.environ.get('S3_REGION') or 'auto',
        )
        client.put_object(Bucket=bucket, Key=key, Body=raw, ContentType=mime)
    except Exception as exc:
        raise StudioStorageError(_STUDIO_STORAGE_ERR, 503) from exc
    return f"{public_base}/{key}" if public_base else f"s3://{bucket}/{key}"


def store_studio_image(image_value: str, entity_id: str, tenant_id=None) -> dict:
    """Uploads base64 A4 session images to tenant-isolated storage/{tenant_id}/studio/..."""
    if not is_base64_image(image_value):
        return {'image_url': (str(image_value or '').strip() or None), 'image_storage_path': None}
    mime, ext, raw = _decode_and_verify_studio_image(image_value)
    tid = resolve_studio_tenant_id(tenant_id)
    safe_id = re.sub(r'[^a-zA-Z0-9_-]', '', str(entity_id or 'session')) or 'session'
    digest = hashlib.sha256(raw).hexdigest()[:12]
    ym = datetime.now(timezone.utc).strftime('%Y%m')
    key = f"{tid}/studio/{ym}/{safe_id}_{digest}.{ext}"

    explicit = (os.environ.get('STORAGE_PROVIDER') or '').strip().lower()
    use_supa = explicit == 'supabase' or (
        explicit not in ('local', 's3') and bool(os.environ.get('SUPABASE_URL'))
        and bool(os.environ.get('SUPABASE_SERVICE_ROLE_KEY') or os.environ.get('SUPABASE_KEY'))
    )
    use_s3 = explicit == 's3' or (explicit not in ('local', 'supabase') and bool(os.environ.get('S3_BUCKET')) and bool(os.environ.get('S3_ACCESS_KEY_ID')))
    if use_supa:
        url = _upload_supabase(key, raw, mime)
    elif use_s3:
        url = _upload_s3(key, raw, mime)
    else:
        dest = Path(resolve_safe_studio_path(key, expected_tenant_id=tid))
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(raw)
        url = f"/api/v1/studio/media/{key}"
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
