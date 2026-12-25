import { el } from '../../utils/ui-dom.js';
import { createWorkspaceList } from './workspace-list.js';
import { shellIcon } from './shell-icon.js';

export function createWorkspacePicker({ store, workspace, scope }) {
    const name = el('span', { className: 'cf-shell-picker__name', text: 'Select workspace' });
    const symbol = el('span', { className: 'cf-shell-picker__mark', text: 'W', attrs: { 'aria-hidden': 'true' } });
    const element = el('details', { className: 'cf-shell-popover cf-shell-picker' });
    const trigger = el('summary', { className: 'cf-shell-popover__trigger', attrs: { 'aria-label': 'Select workspace' } }, symbol, name, shellIcon('chevron'));
    function close({ focus = false } = {}) { element.open = false; if (focus) trigger.focus(); }
    const list = createWorkspaceList({ store, workspace, scope, compact: true, onSelect: () => close({ focus: true }) });
    const panel = el('div', { className: 'cf-shell-popover__panel cf-shell-picker__panel' },
        el('div', { className: 'cf-shell-popover__heading', text: 'Your workspaces' }), list,
        el('a', { className: 'cf-shell-popover__link', text: 'View all workspaces', attrs: { href: '/organizations' } }));
    element.append(trigger, panel);
    scope.listen(element, 'toggle', () => {
        if (element.open && ['idle', 'error'].includes(workspace.getDirectory().status)) void workspace.load(1);
    });
    scope.subscribe(store, state => {
        name.textContent = state.status === 'ready' ? state.current.name : state.status === 'loading' ? 'Verifying workspace…' : state.status === 'unavailable' ? 'Workspace unavailable' : 'Select workspace';
        symbol.textContent = state.status === 'ready' ? state.current.name.trim().slice(0, 1).toUpperCase() : 'W';
        trigger.title = name.textContent;
        trigger.setAttribute('aria-label', 'Select workspace' + (state.status === 'ready' ? ': ' + state.current.name : ''));
    }, { selector: state => state.workspace, immediate: true });
    return { element, trigger, close };
}
