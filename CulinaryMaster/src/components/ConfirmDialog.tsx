import { AlertTriangle, X } from 'lucide-react';

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  message: string;
  confirmText?: string;
  cancelText?: string;
  onConfirm: () => void;
  onCancel: () => void;
  variant?: 'danger' | 'warning' | 'info';
}

export function ConfirmDialog({ open, title, message, confirmText = '确认', cancelText = '取消', onConfirm, onCancel, variant = 'info' }: ConfirmDialogProps) {
  if (!open) return null;
  return <div className="confirm-dialog-backdrop" role="presentation" onClick={onCancel}><section className={`confirm-dialog confirm-dialog-${variant}`} role="alertdialog" aria-modal="true" aria-labelledby="confirm-dialog-title" onClick={event => event.stopPropagation()}><header><h2 id="confirm-dialog-title"><AlertTriangle size={18} />{title}</h2><button type="button" onClick={onCancel} aria-label="关闭"><X size={17} /></button></header><p>{message}</p><footer><button type="button" className="btn secondary" onClick={onCancel}>{cancelText}</button><button type="button" className={`btn ${variant === 'danger' ? 'danger' : 'primary'}`} onClick={onConfirm}>{confirmText}</button></footer></section></div>;
}
