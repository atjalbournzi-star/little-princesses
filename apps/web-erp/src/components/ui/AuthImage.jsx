import React, { useEffect, useState } from 'react';
import { apiFetch } from '../../services/api/apiClient.js';

const _blobCache = new Map();

const isProtectedMedia = (src) =>
  typeof src === 'string' && (src.startsWith('/static/uploads/') || src.startsWith('/api/v1/media/'));

export default function AuthImage({ src, alt = '', className = '', fallback = null, ...rest }) {
  const [resolved, setResolved] = useState(() => (isProtectedMedia(src) ? (_blobCache.get(src) || '') : (src || '')));

  useEffect(() => {
    if (!src) { setResolved(''); return; }
    if (!isProtectedMedia(src)) { setResolved(src); return; }
    if (_blobCache.has(src)) { setResolved(_blobCache.get(src)); return; }
    let active = true;
    apiFetch(src, { silent: true })
      .then((res) => (res.ok ? res.blob() : null))
      .then((blob) => {
        if (!blob) return;
        const url = URL.createObjectURL(blob);
        _blobCache.set(src, url);
        if (active) setResolved(url);
      })
      .catch(() => {});
    return () => { active = false; };
  }, [src]);

  if (!resolved) return fallback;
  return <img src={resolved} alt={alt} className={className} {...rest} />;
}
