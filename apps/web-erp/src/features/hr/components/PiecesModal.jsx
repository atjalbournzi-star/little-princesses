import React from 'react';
import { PieceRateDetailsModal, PiecesModal as _ext_PiecesModal } from './PieceRateDetailsModal.jsx';

// PiecesModal.jsx - Backward compatibility facade for PieceRateDetailsModal
export function PiecesModal(props) {
  const ModalComponent = PieceRateDetailsModal || _ext_PiecesModal;
  if (!ModalComponent || ModalComponent === PiecesModal) {
    return null;
  }
  return React.createElement(ModalComponent, props);
}

export default PiecesModal;
