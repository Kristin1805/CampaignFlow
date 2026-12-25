import { el } from '../../utils/ui-dom.js';
import { createButton } from '../buttons/create-button.js';

export function createDropdown({ label, items = [] } = {}) {
    if (!label) throw new TypeError('Dropdowns need a label');
    const element = el('details', { className: 'cf-dropdown' });
    const trigger = el('summary', { className: 'cf-dropdown__trigger', text: label });
    const panel = el('div', { className: 'cf-dropdown__panel' });
    const close = ({ restoreFocus = false } = {}) => { element.open = false; if (restoreFocus) trigger.focus(); };
    for (const item of items) {
        panel.append(createButton({ label: item.label, disabled: item.disabled, variant: 'ghost', onClick: () => { close({ restoreFocus: true }); item.onSelect?.(); } }));
    }
    element.append(trigger, panel);
    element.addEventListener('keydown', event => { if (event.key === 'Escape' && element.open) { event.preventDefault(); close({ restoreFocus: true }); } });
    element.addEventListener('focusout', event => { if (element.open && event.relatedTarget && !element.contains(event.relatedTarget)) close(); });
    return { element, close };
}
