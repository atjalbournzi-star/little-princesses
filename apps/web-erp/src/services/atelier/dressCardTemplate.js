import { DressCardCanvas } from './dressCardCanvas.js';
import { DressCardShare } from './dressCardShare.js';

/**
 * ============================================================================
 * dressCardTemplate.js — Luxury Canvas & Export Facade for Dress Cards
 * Domain: Tailoring & Atelier Services | Architecture Standard: Rule 3 & 4
 * ============================================================================
 */

const Canvas = DressCardCanvas || {};
  const Share = DressCardShare || {};

  const DressCardTemplate = {
    drawDressCardQR: Share.drawDressCardQR || drawDressCardQR,
    renderDressCardToCanvas: Canvas.renderDressCardToCanvas || renderDressCardToCanvas,
    downloadDressCardImage: Canvas.downloadDressCardImage || downloadDressCardImage,
    copyDressCardImage: Canvas.copyDressCardImage || copyDressCardImage,
    shareDressCardWhatsApp: Share.shareDressCardWhatsApp || shareDressCardWhatsApp
  };

export const drawDressCardQR = DressCardTemplate.drawDressCardQR;
export const renderDressCardToCanvas = DressCardTemplate.renderDressCardToCanvas;
export const downloadDressCardImage = DressCardTemplate.downloadDressCardImage;
export const copyDressCardImage = DressCardTemplate.copyDressCardImage;
export const shareDressCardWhatsApp = DressCardTemplate.shareDressCardWhatsApp;

export { DressCardTemplate };
