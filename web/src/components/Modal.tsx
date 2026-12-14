import { useEffect, useRef, type ReactNode } from 'react';
import { X } from 'lucide-react';
import { useI18n } from '../i18n/I18nProvider';

export function Modal({ title, onClose, children, wide = false }: {
  title: string; onClose: () => void; children: ReactNode; wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const { locale } = useI18n();
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    dialog.querySelector<HTMLElement>('[data-focus]')?.focus();
    return () => dialog.close();
  }, []);
  return (
    <dialog className={wide ? 'sheet wide' : 'sheet'} ref={ref}
      aria-label={title} onCancel={onClose}
      onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <div className="sheet-body">
        <header>
          <h2>{title}</h2>
          <button type="button" className="icon" onClick={onClose} aria-label={locale === 'zh-CN' ? '关闭' : 'Close'}>
            <X size={20} />
          </button>
        </header>
        {children}
      </div>
    </dialog>
  );
}
