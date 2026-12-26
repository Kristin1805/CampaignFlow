import { el } from '../../utils/ui-dom.js';

// A single membership is a fixed agency identity, not a workspace switcher.
export function createWorkspacePicker({ store, scope }) {
    const name = el('span', { className: 'cf-shell-picker__name', text: 'Checking agency…' });
    const mark = el('span', { className: 'cf-shell-picker__mark', text: 'A', attrs: { 'aria-hidden': 'true' } });
    const identity = el('a', { className: 'cf-agency-header__identity', attrs: { href: '/organizations', 'aria-label': 'Agency settings' } }, mark, name);
    const switchLink = el('a', { className: 'cf-agency-header__switch', text: 'Switch agency', attrs: { href: '/agency/select', hidden: true } });
    const element = el('div', { className: 'cf-agency-header' }, identity, switchLink);
    function update() {
        const { workspace, workspaceDirectory } = store.getState();
        const current = workspace.status === 'ready' ? workspace.current : null;
        name.textContent = current?.name || 'Checking agency…';
        mark.textContent = current ? Array.from(current.name.trim())[0].toUpperCase() : 'A';
        identity.title = name.textContent;
        switchLink.hidden = workspaceDirectory.status !== 'ready' || workspaceDirectory.count <= 1;
    }
    scope.subscribe(store, update, { selector: state => state.workspace });
    scope.subscribe(store, update, { selector: state => state.workspaceDirectory });
    update();
    return { element };
}
