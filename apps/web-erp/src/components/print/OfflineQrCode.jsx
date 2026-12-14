import React, { useEffect, useState } from 'react';
import QRCode from 'qrcode';

/**
 * OfflineQrCode.jsx  100% Local Offline QR Code Renderer
 * Outputs a base64 PNG <img> so PrintModal innerHTML serialization always prints cleanly offline.
 */
export function OfflineQrCode({ value, size = 110, alt = 'QR Code', className = 'w-24 h-24' }) {
  const [dataUrl, setDataUrl] = useState('');

  useEffect(() => {
    let cancelled = false;
    const text = String(value || '').trim();
    if (!text) {
      setDataUrl('');
      return () => { cancelled = true; };
    }
    QRCode.toDataURL(text, {
      width: size,
      margin: 1,
      errorCorrectionLevel: 'M',
      color: { dark: '#000000', light: '#FFFFFF' },
    })
      .then((url) => { if (!cancelled) setDataUrl(url); })
      .catch(() => { if (!cancelled) setDataUrl(''); });
    return () => { cancelled = true; };
  }, [value, size]);

  if (!dataUrl) {
    return (
      <div
        className={`${className} flex items-center justify-center bg-gray-50 text-[8px] font-mono text-gray-400`}
        aria-label={alt}
      >
        QR
      </div>
    );
  }

  return <img src={dataUrl} alt={alt} className={className} />;
}

export default OfflineQrCode;
