import { el, uiId } from '../../utils/ui-dom.js';

export function createTabs({ label = 'Sections', items = [], initialIndex = 0, onChange } = {}) {
    if (!items.length) throw new TypeError('Tabs need at least one item');
    const element = el('div', { className: 'cf-tabs' });
    const list = el('div', { className: 'cf-tabs__list', attrs: { role: 'tablist', 'aria-label': label } });
    const buttons = [];
    const panels = [];
    let selected = -1;
    items.forEach((item, index) => {
        const tabId = uiId('cf-tab');
        const panelId = uiId('cf-panel');
        const button = el('button', { className: 'cf-tabs__tab', text: item.label, attrs: { type: 'button', role: 'tab', id: tabId, 'aria-controls': panelId } });
        const panel = el('div', { className: 'cf-tabs__panel', attrs: { role: 'tabpanel', id: panelId, 'aria-labelledby': tabId, tabindex: '0' } }, item.content);
        button.addEventListener('click', () => select(index));
        button.addEventListener('keydown', event => {
            const target = { ArrowRight: (index + 1) % items.length, ArrowLeft: (index + items.length - 1) % items.length, Home: 0, End: items.length - 1 }[event.key];
            if (target != null) { event.preventDefault(); select(target, { focus: true }); }
        });
        buttons.push(button); panels.push(panel); list.append(button);
    });
    element.append(list, ...panels);
    function select(index, { focus = false, notify = true } = {}) {
        if (!Number.isInteger(index) || index < 0 || index >= items.length) throw new RangeError('Invalid tab index');
        const changed = index !== selected;
        selected = index;
        buttons.forEach((button, i) => { button.tabIndex = i === index ? 0 : -1; button.setAttribute('aria-selected', String(i === index)); panels[i].hidden = i !== index; });
        if (focus) buttons[index].focus();
        if (changed && notify) onChange?.(index);
    }
    select(initialIndex, { notify: false });
    return { element, select, getSelected: () => selected };
}
