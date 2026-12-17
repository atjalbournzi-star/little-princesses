# scripts/backup_encrypted_offsite.py
# AES-256-GCM Encrypted Off-Site Backup Orchestrator (wraps backup_erp_daily + SHA-256 Manifest + Local/S3/R2/B2)
# Architectural Standards: Strictly <= 220 lines per file

import argparse
import datetime
import hashlib
import hmac
import json
import os
import pathlib
import shutil
import sys
import tempfile
import urllib.request
from urllib.parse import urlparse
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT_DIR = pathlib.Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

MAGIC = b'LPB1'
SALT_LEN = 16
NONCE_LEN = 12


def _sha256_file(path: pathlib.Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(65536), b''):
            h.update(chunk)
    return h.hexdigest()


def _derive_key(passphrase: str, salt: bytes) -> bytes:
    raw = str(passphrase or '').strip().encode('utf-8')
    if len(raw) < 16:
        raise ValueError('BACKUP_ENCRYPTION_KEY must be at least 16 characters.')
    return hashlib.pbkdf2_hmac('sha256', raw, salt, 200_000, dklen=32)


def _build_aad(tenant_id: str, plain_sha256: str) -> bytes:
    return f'LP-ERP-BACKUP-V1|{tenant_id}|{plain_sha256}'.encode('utf-8')


def encrypt_backup_file(
    plain_path,
    out_enc_path,
    encryption_key: str,
    *,
    tenant_id: str = 'SYSTEM',
    meta: dict = None,
) -> dict:
    src = pathlib.Path(plain_path)
    dst = pathlib.Path(out_enc_path)
    dst.parent.mkdir(parents=True, exist_ok=True)
    plain_bytes = src.read_bytes()
    plain_sha = hashlib.sha256(plain_bytes).hexdigest()
    salt = os.urandom(SALT_LEN)
    nonce = os.urandom(NONCE_LEN)
    aad = _build_aad(tenant_id, plain_sha)
    ct = AESGCM(_derive_key(encryption_key, salt)).encrypt(nonce, plain_bytes, aad)
    blob = MAGIC + salt + nonce + ct
    dst.write_bytes(blob)
    cipher_sha = hashlib.sha256(blob).hexdigest()
    manifest = {
        'format_version': 'LPB1',
        'algorithm': 'AES-256-GCM',
        'kdf': 'PBKDF2-HMAC-SHA256-200000',
        'tenant_id': tenant_id,
        'source_filename': src.name,
        'encrypted_filename': dst.name,
        'plain_size_bytes': len(plain_bytes),
        'cipher_size_bytes': len(blob),
        'plain_sha256': plain_sha,
        'cipher_sha256': cipher_sha,
        'created_utc': datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
        'schemas_covered': (meta or {}).get('schemas_covered') or ['public', 'studio', 'marketing'],
        'tables_count': (meta or {}).get('tables_count', 0),
        'total_records': (meta or {}).get('total_records', 0),
        'media_count': (meta or {}).get('media_count', 0),
    }
    man_path = dst.with_suffix(dst.suffix + '.manifest.json')
    sha_path = dst.with_suffix(dst.suffix + '.sha256')
    man_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    sha_path.write_text(f'{cipher_sha}  {dst.name}\n', encoding='utf-8')
    return {'encrypted_path': str(dst), 'manifest_path': str(man_path), 'sha256_path': str(sha_path), 'manifest': manifest}


def decrypt_and_verify_backup(enc_path, out_plain_path, encryption_key: str, manifest_path=None) -> dict:
    enc_p = pathlib.Path(enc_path)
    man_p = pathlib.Path(manifest_path) if manifest_path else enc_p.with_suffix(enc_p.suffix + '.manifest.json')
    manifest = json.loads(man_p.read_text(encoding='utf-8'))
    blob = enc_p.read_bytes()
    actual_cipher_sha = hashlib.sha256(blob).hexdigest()
    if actual_cipher_sha != manifest.get('cipher_sha256'):
        raise ValueError('Encrypted backup SHA-256 mismatch (tampered or corrupted artifact).')
    if len(blob) <= 4 + SALT_LEN + NONCE_LEN + 16 or blob[:4] != MAGIC:
        raise ValueError('Invalid encrypted backup envelope header.')
    salt = blob[4:4 + SALT_LEN]
    nonce = blob[4 + SALT_LEN:4 + SALT_LEN + NONCE_LEN]
    ct = blob[4 + SALT_LEN + NONCE_LEN:]
    aad = _build_aad(manifest['tenant_id'], manifest['plain_sha256'])
    plain = AESGCM(_derive_key(encryption_key, salt)).decrypt(nonce, ct, aad)
    actual_plain_sha = hashlib.sha256(plain).hexdigest()
    if actual_plain_sha != manifest.get('plain_sha256'):
        raise ValueError('Decrypted payload SHA-256 mismatch.')
    out_p = pathlib.Path(out_plain_path)
    out_p.parent.mkdir(parents=True, exist_ok=True)
    out_p.write_bytes(plain)
    return {'verified': True, 'output_path': str(out_p), 'plain_sha256': actual_plain_sha, 'size_bytes': len(plain)}


def _s3_put_object(file_path: pathlib.Path, object_key: str) -> str:
    endpoint = os.getenv('BACKUP_S3_ENDPOINT', '').strip().rstrip('/')
    bucket = os.getenv('BACKUP_S3_BUCKET', '').strip()
    region = os.getenv('BACKUP_S3_REGION', 'auto').strip() or 'auto'
    ak = os.getenv('BACKUP_S3_ACCESS_KEY_ID', '').strip()
    sk = os.getenv('BACKUP_S3_SECRET_ACCESS_KEY', '').strip()
    if not (endpoint and bucket and ak and sk):
        raise ValueError('Incomplete S3/R2/B2 configuration in environment.')
    if not endpoint.lower().startswith(('https://', 'http://')):
        raise ValueError('Invalid BACKUP_S3_ENDPOINT scheme.')
    payload = file_path.read_bytes()
    payload_hash = hashlib.sha256(payload).hexdigest()
    now = datetime.datetime.now(datetime.timezone.utc)
    amz_date, date_stamp = now.strftime('%Y%m%dT%H%M%SZ'), now.strftime('%Y%m%d')
    url = f'{endpoint}/{bucket}/{object_key.lstrip("/")}'
    parsed = urlparse(url)
    canon_hdrs = f'host:{parsed.netloc}\nx-amz-content-sha256:{payload_hash}\nx-amz-date:{amz_date}\n'
    signed_hdrs = 'host;x-amz-content-sha256;x-amz-date'
    canon_req = f'PUT\n{parsed.path}\n\n{canon_hdrs}\n{signed_hdrs}\n{payload_hash}'
    scope = f'{date_stamp}/{region}/s3/aws4_request'
    str_to_sign = f'AWS4-HMAC-SHA256\n{amz_date}\n{scope}\n{hashlib.sha256(canon_req.encode()).hexdigest()}'
    k_date = hmac.new(('AWS4' + sk).encode(), date_stamp.encode(), hashlib.sha256).digest()
    k_reg = hmac.new(k_date, region.encode(), hashlib.sha256).digest()
    k_svc = hmac.new(k_reg, b's3', hashlib.sha256).digest()
    k_sig = hmac.new(k_svc, b'aws4_request', hashlib.sha256).digest()
    sig = hmac.new(k_sig, str_to_sign.encode(), hashlib.sha256).hexdigest()
    auth = f'AWS4-HMAC-SHA256 Credential={ak}/{scope}, SignedHeaders={signed_hdrs}, Signature={sig}'
    hdrs = {'x-amz-date': amz_date, 'x-amz-content-sha256': payload_hash, 'Authorization': auth, 'Content-Type': 'application/octet-stream'}
    req = urllib.request.Request(url, data=payload, headers=hdrs, method='PUT')
    with urllib.request.urlopen(req, timeout=30) as resp:  # nosec B310
        if not (200 <= getattr(resp, 'status', 500) < 300):
            raise RuntimeError(f'Off-site S3 upload failed with HTTP {resp.status}')
    return url


def upload_offsite(enc_path, manifest_path, sha_path, *, provider: str = None, local_dir: str = None) -> dict:
    prov = (provider or os.getenv('BACKUP_OFFSITE_PROVIDER', 'local')).strip().lower()
    files = [pathlib.Path(enc_path), pathlib.Path(manifest_path), pathlib.Path(sha_path)]
    if prov == 'local':
        dst_dir = pathlib.Path(local_dir or os.getenv('BACKUP_OFFSITE_LOCAL_DIR', './backups_encrypted'))
        dst_dir.mkdir(parents=True, exist_ok=True)
        copied = []
        for f in files:
            target = dst_dir / f.name
            if f.resolve() != target.resolve():
                shutil.copy2(f, target)
            copied.append(str(target))
        return {'provider': 'local', 'locations': copied}
    if prov in ('s3', 'r2', 'b2'):
        prefix = os.getenv('BACKUP_S3_PREFIX', 'lp-erp-backups').strip('/')
        urls = [_s3_put_object(f, f'{prefix}/{f.name}') for f in files]
        return {'provider': prov, 'locations': urls}
    raise ValueError(f'Unsupported BACKUP_OFFSITE_PROVIDER: {prov!r}')


def run_encrypted_offsite_backup(*, tenant_id: str = None, encryption_key: str = None, provider: str = None, out_dir: str = None, media_root: str = None) -> dict:
    key = (encryption_key or os.getenv('BACKUP_ENCRYPTION_KEY', '')).strip()
    if len(key) < 16:
        raise ValueError('BACKUP_ENCRYPTION_KEY is required (>= 16 chars) for encrypted off-site backup.')
    from scripts.backup_erp_daily import run_erp_backup
    with tempfile.TemporaryDirectory(prefix='lp_enc_bkp_') as tmp:
        bkp = run_erp_backup(backup_dir=tmp, max_keep=1, tenant_id=tenant_id, media_root=media_root)
        src_zip = pathlib.Path(bkp['zip_path'])
        stage_dir = pathlib.Path(out_dir or os.getenv('BACKUP_OFFSITE_LOCAL_DIR', './backups_encrypted'))
        enc_out = stage_dir / f'{src_zip.name}.enc'
        enc = encrypt_backup_file(src_zip, enc_out, key, tenant_id=bkp['tenant_id'], meta=bkp)
        up = upload_offsite(enc['encrypted_path'], enc['manifest_path'], enc['sha256_path'], provider=provider, local_dir=str(stage_dir))
        return {'success': True, 'tenant_id': bkp['tenant_id'], 'upload': up, **enc}


def main() -> int:
    ap = argparse.ArgumentParser(description='AES-256-GCM Encrypted Off-Site ERP Backup')
    ap.add_argument('--tenant-id', default=None)
    ap.add_argument('--provider', default=None, choices=['local', 's3', 'r2', 'b2'])
    ap.add_argument('--out-dir', default=None)
    args = ap.parse_args()
    res = run_encrypted_offsite_backup(tenant_id=args.tenant_id, provider=args.provider, out_dir=args.out_dir)
    m = res['manifest']
    print(f"OK ENCRYPTED BACKUP tenant={res['tenant_id']} file={res['encrypted_path']} cipher_sha256={m['cipher_sha256'][:16]}... provider={res['upload']['provider']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
