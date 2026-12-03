import React, { useState, useRef } from 'react';

// src/features/products/components/ProductImageUploader.jsx
// مكون رفع ومعاينة صور الفساتين (Drag & Drop / File Upload + Thumbnail Preview)



export function ProductImageUploader({ imageUrl = "", setImageUrl }) {
const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);

  const processFile = (file) => {
    if (!file || !file.type.startsWith("image/")) return;
    const reader = new FileReader();
    reader.onload = (e) => {
      setImageUrl(e.target.result);
    };
    reader.readAsDataURL(file);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      processFile(e.dataTransfer.files[0]);
    }
  };

  const handleDragOver = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(true);
  };

  const handleDragLeave = (e) => {
    e.preventDefault();
    e.stopPropagation();
    setIsDragging(false);
  };

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      processFile(e.target.files[0]);
    }
  };

  return (
    <div className="w-full">
      <input
        ref={fileInputRef}
        type="file"
        accept="image/*"
        onChange={handleFileChange}
        className="hidden"
      />

      {imageUrl ? (
        <div className="h-16 p-2 bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-700 flex items-center justify-between gap-2 shadow-xs">
          <div className="h-12 w-12 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-950 flex items-center justify-center overflow-hidden shrink-0">
            <img
              src={imageUrl}
              alt="معاينة الموديل"
              className="h-full w-full object-contain object-center"
            />
          </div>
          <div className="flex-1 min-w-0">
            <span className="text-xs font-bold text-slate-900 dark:text-white block truncate">
              تم تحميل صورة الموديل بنجاح ✅
            </span>
            <span className="text-[10px] text-slate-500 dark:text-slate-400 block truncate">
              جاهزة للعرض الكامل في الكتالوج والتكت
            </span>
          </div>
          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              className="h-7 px-3 rounded-full bg-slate-100 hover:bg-slate-200 dark:bg-slate-800 dark:hover:bg-slate-700 text-[10.5px] font-bold text-slate-700 dark:text-slate-200 border border-slate-200 dark:border-slate-700 transition cursor-pointer"
            >
              🔄 تغيير
            </button>
            <button
              type="button"
              onClick={() => setImageUrl("")}
              className="h-7 px-2.5 rounded-full bg-rose-50 hover:bg-rose-100 dark:bg-rose-950/40 dark:hover:bg-rose-900/60 text-[10.5px] font-bold text-rose-600 dark:text-rose-300 border border-rose-200 dark:border-rose-800/60 transition cursor-pointer"
            >
              🗑️ حذف
            </button>
          </div>
        </div>
      ) : (
        <div
          onDrop={handleDrop}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onClick={() => fileInputRef.current?.click()}
          className={`h-16 w-full border-2 border-dashed rounded-2xl flex items-center justify-center gap-2 transition cursor-pointer select-none ${
            isDragging
              ? "border-rose-400 bg-rose-50/70 dark:bg-pink-950/25 text-rose-800 dark:text-white"
              : "border-slate-300 dark:border-slate-700 bg-slate-50/80 dark:bg-slate-900/50 hover:border-rose-400 text-slate-600 dark:text-slate-300"
          }`}
        >
          <span className="text-sm">📸</span>
          <span className="text-xs font-medium text-slate-600 dark:text-slate-300">
            اسحب صورة الفستان أو <span className="text-rose-700 dark:text-pink-400 underline font-bold">تصفح</span>
          </span>
        </div>
      )}
    </div>
  );
}

export default ProductImageUploader;
