import { useEffect } from 'react';

export function useModalFocus(open: string, close: () => void) {
  useEffect(() => {
    if (!open) return;
    const previous = document.activeElement as HTMLElement;
    const dialog = document.querySelector<HTMLElement>('[role="dialog"]');
    if (!dialog) return;
    const roots = Array.from(document.querySelectorAll<HTMLElement>('header, .layout, nav'));
    const old = roots.map(el => el.inert);
    roots.forEach(el => { if (!el.contains(dialog)) el.inert = true; });
    const focusable = () => Array.from(dialog.querySelectorAll<HTMLElement>('summary, button:not(:disabled), a[href], input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex="0"]')).filter(el => el.getClientRects().length > 0);
    (focusable()[0] || dialog).focus();
    function key(e: KeyboardEvent) {
      if (document.querySelector('dialog[open]')) return;
      if (e.key === 'Escape') { e.preventDefault(); close(); }
      if (e.key !== 'Tab') return;
      const items = focusable();
      const first = items[0] || dialog, last = items.at(-1) || dialog;
      if (e.shiftKey && (document.activeElement === first || !dialog.contains(document.activeElement))) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && (document.activeElement === last || !dialog.contains(document.activeElement))) { e.preventDefault(); first.focus(); }
    }
    document.addEventListener('keydown', key, true);
    return () => {
      document.removeEventListener('keydown', key, true);
      roots.forEach((el,i) => { el.inert = old[i]; });
      if (previous?.isConnected) previous.focus();
    };
  }, [open]);
}
