import React, { useEffect, useId, useRef } from 'react';
import { Loader2, X } from 'lucide-react';

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger' | 'accent';
  size?: 'sm' | 'md' | 'lg';
  loading?: boolean;
}

export const Button: React.FC<ButtonProps> = ({
  variant = 'primary',
  size = 'md',
  loading = false,
  disabled,
  className = '',
  children,
  type = 'button',
  ...rest
}) => {
  const base =
    'inline-flex items-center justify-center gap-2 font-medium rounded-xl transition-all duration-150 cursor-pointer disabled:opacity-55 disabled:cursor-not-allowed active:scale-[0.99]';
  const variants: Record<string, string> = {
    primary:
      'bg-gradient-to-r from-[#7047D7] to-[#8C62E8] text-white hover:from-[#5F39C4] hover:to-[#794FE0] shadow-[0_4px_14px_rgba(112,71,215,0.22)]',
    secondary:
      'bg-[#FFFFFF] text-[#28243A] border border-[#E9E2F3] hover:bg-[#FAF8FF] hover:border-[#8C62E8]/60 shadow-[0_1px_2px_rgba(40,36,58,0.03)]',
    ghost: 'bg-transparent text-[#28243A] hover:bg-[#F4EEFF] hover:text-[#7047D7]',
    danger: 'bg-[#FFF0F7] text-[#B4236C] border border-[#E88ABF] hover:bg-[#FCE2EF]',
    accent: 'bg-[#F4EEFF] text-[#7047D7] border border-[#E9E2F3] hover:bg-[#EAE0FF]',
  };
  const sizes: Record<string, string> = {
    sm: 'text-xs px-3 py-2 min-h-[34px]',
    md: 'text-sm px-4 py-2.5 min-h-[40px]',
    lg: 'text-sm px-5 py-3 min-h-[46px]',
  };

  return (
    <button
      type={type}
      disabled={disabled || loading}
      className={`${base} ${variants[variant]} ${sizes[size]} ${className}`}
      {...rest}
    >
      {loading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
};

export const Card: React.FC<{
  children: React.ReactNode;
  className?: string;
}> = ({ children, className = '' }) => (
  <div className={`pw-card p-5 ${className}`}>{children}</div>
);

export const Badge: React.FC<{
  children: React.ReactNode;
  tone?: 'purple' | 'pink' | 'neutral' | 'success' | 'danger';
  className?: string;
}> = ({ children, tone = 'purple', className = '' }) => {
  const tones: Record<string, string> = {
    purple: 'bg-[#F4EEFF] text-[#7047D7] border-[#E9E2F3]',
    pink: 'bg-[#FFF0F7] text-[#B4236C] border-[#F5C2DE]',
    neutral: 'bg-[#FAF8FF] text-[#817B91] border-[#E9E2F3]',
    success: 'bg-[#ECFDF3] text-[#067647] border-[#ABEFC6]',
    danger: 'bg-[#FEF3F2] text-[#B42318] border-[#FECDCA]',
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-tight ${tones[tone]} ${className}`}
    >
      {children}
    </span>
  );
};

export const PageHeader: React.FC<{
  title: string;
  subtitle: string;
  eyebrow?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, eyebrow, actions }) => (
  <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between pb-5 border-b border-[#E9E2F3]">
    <div className="min-w-0">
      {eyebrow && (
        <span className="font-mono-tech inline-block text-[10px] font-semibold uppercase tracking-[0.18em] text-[#7047D7] mb-1">
          {eyebrow}
        </span>
      )}
      <h1 className="font-editorial text-3xl sm:text-[34px] font-semibold tracking-tight text-[#28243A] leading-tight">
        {title}
      </h1>
      <p className="mt-1 text-sm text-[#817B91] max-w-2xl">{subtitle}</p>
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2 shrink-0">{actions}</div>}
  </div>
);

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="pw-card pw-dot-grid relative overflow-hidden flex flex-col items-center justify-center text-center py-16 px-6 bg-[#FAF8FF]/80">
    <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-[#F4EEFF] to-[#FFF0F7] border border-[#E9E2F3] text-[#7047D7] shadow-xs">
      {icon}
    </div>
    <h2 className="font-editorial text-xl font-semibold text-[#28243A]">{title}</h2>
    <p className="mt-1.5 max-w-md text-sm text-[#817B91] leading-relaxed">{description}</p>
    {action && <div className="mt-6">{action}</div>}
  </div>
);

/** Native accessible <dialog> Modal */
export const Modal: React.FC<{
  open: boolean;
  onClose: () => void;
  title: string;
  maxWidthClass?: string;
  children: React.ReactNode;
}> = ({ open, onClose, title, maxWidthClass = 'w-full max-w-2xl', children }) => {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) {
      dlg.showModal();
    } else if (!open && dlg.open) {
      dlg.close();
    }
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={() => {
        if (dialogRef.current) dialogRef.current.returnValue = '';
        onClose();
      }}
      className={`${maxWidthClass} p-0 overflow-hidden`}
    >
      <div className="flex items-center justify-between border-b border-[#E9E2F3] bg-[#FAF8FF] px-6 py-4">
        <h1 id={titleId} className="font-editorial text-xl font-semibold text-[#28243A] truncate pr-4">
          {title}
        </h1>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close dialog"
          className="rounded-lg border border-transparent p-1.5 text-[#817B91] hover:border-[#E9E2F3] hover:bg-[#FFFFFF] hover:text-[#28243A]"
        >
          <X className="h-4 w-4" aria-hidden="true" />
        </button>
      </div>
      <div className="p-6 max-h-[80vh] overflow-y-auto bg-[#FFFFFF]">{children}</div>
    </dialog>
  );
};

export const ConfirmDialog: React.FC<{
  open: boolean;
  onClose: () => void;
  onConfirm: () => void;
  title: string;
  description: string;
  confirmLabel?: string;
  loading?: boolean;
}> = ({
  open,
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = 'Delete',
  loading = false,
}) => {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dlg = dialogRef.current;
    if (!dlg) return;
    if (open && !dlg.open) dlg.showModal();
    else if (!open && dlg.open) dlg.close();
  }, [open]);

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={() => {
        if (dialogRef.current) dialogRef.current.returnValue = '';
        onClose();
      }}
      className="w-full max-w-md p-6"
    >
      <h1 id={titleId} className="font-editorial text-xl font-semibold text-[#28243A]">
        {title}
      </h1>
      <p className="mt-2 text-sm text-[#817B91] leading-relaxed">{description}</p>
      <div className="mt-6 flex items-center justify-end gap-2">
        <Button variant="secondary" onClick={onClose} autoFocus>
          Cancel
        </Button>
        <Button variant="danger" loading={loading} onClick={onConfirm}>
          {confirmLabel}
        </Button>
      </div>
    </dialog>
  );
};
