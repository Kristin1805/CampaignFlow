import { el, uiId } from '../../utils/ui-dom.js';
import { createButton } from '../buttons/create-button.js';

export function createModal({ title, content, footer, onClose } = {}) {
    if (!title) throw new TypeError('Dialogs need a title');
    const id = uiId('cf-dialog');
    const heading = el('h2', { text: title, attrs: { id, tabindex: '-1' } });
    const element = el('dialog', { className: 'cf-dialog', attrs: { 'aria-labelledby': id } });
    let opener = null;
    let open = false;
    let pendingClose = false;
    function close(value = '') {
        if (element.open) { pendingClose = true; element.close(value); }
    }
    element.append(el('header', { className: 'cf-dialog__header' }, heading, createButton({ label: 'Close dialog', icon: '×', iconOnly: true, variant: 'ghost', onClick: () => close() })), el('div', { className: 'cf-dialog__body' }, content));
    if (footer != null) element.append(el('footer', { className: 'cf-dialog__footer' }, footer));
    element.addEventListener('cancel', event => { event.preventDefault(); close(); });
    function finishClose() {
        if (!open) return;
        open = false;
        pendingClose = false;
        const previous = opener;
        opener = null;
        if (previous?.isConnected && !previous.disabled) previous.focus();
        onClose?.(element.returnValue);
    }
    element.addEventListener('close', finishClose);
    function show({ initialFocus } = {}) {
        if (open || pendingClose) return;
        if (!element.isConnected) throw new Error('Mount the dialog before opening it');
        opener = document.activeElement;
        element.returnValue = '';
        element.showModal();
        open = true;
        const target = initialFocus && element.contains(initialFocus) ? initialFocus : heading;
        target.focus();
    }
    function destroy() {
        if (element.open) element.close('');
        finishClose();
        element.remove();
    }
    return { element, open: show, close, destroy };
}

export function createConfirmDialog({ title = 'Confirm action', message, confirmLabel = 'Confirm', cancelLabel = 'Cancel', danger = false } = {}) {
    let resolveResult = null;
    const cancel = createButton({ label: cancelLabel, variant: 'secondary', onClick: () => modal.close('cancel') });
    const confirm = createButton({ label: confirmLabel, variant: danger ? 'danger' : 'primary', onClick: () => modal.close('confirm') });
    const modal = createModal({ title, content: el('p', { text: message }), footer: [cancel, confirm], onClose: result => { const resolve = resolveResult; resolveResult = null; resolve?.(result === 'confirm'); } });
    function open() {
        if (resolveResult) throw new Error('Confirmation already open');
        modal.open({ initialFocus: cancel });
        return new Promise(resolve => { resolveResult = resolve; });
    }
    return { ...modal, open };
}
