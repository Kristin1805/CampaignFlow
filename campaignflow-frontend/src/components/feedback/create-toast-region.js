import { el, choice } from '../../utils/ui-dom.js';
import { createButton } from '../buttons/create-button.js';

export function createToastRegion() {
    const element = el('section', { className: 'cf-toasts', attrs: { 'aria-label': 'Notifications' } });
    const announcer = el('div', { className: 'cf-sr-only', attrs: { role: 'status', 'aria-live': 'polite', 'aria-atomic': 'true' } });
    element.append(announcer);
    const active = new Set();
    function notify({ title, message, tone = 'info' } = {}) {
        const variant = choice(tone, ['info', 'success', 'warning', 'danger'], 'info');
        const toast = el('div', { className: `cf-toast cf-alert--${variant}` }, el('div', {}, title && el('strong', { text: title }), el('div', { text: message })));
        const dismiss = () => { active.delete(dismiss); toast.remove(); };
        toast.append(createButton({ label: 'Dismiss', iconOnly: true, icon: '×', variant: 'ghost', onClick: dismiss }));
        element.append(toast);
        active.add(dismiss);
        announcer.textContent = [title, message].filter(Boolean).join('. ');
        return dismiss;
    }
    function destroy() {
        for (const dismiss of active) dismiss();
        element.remove();
    }
    return { element, notify, destroy };
}
