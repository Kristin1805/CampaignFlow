import { el } from '../../utils/ui-dom.js';
import { createButton, createSpinner } from '../../components/ui.js';

export function workspaceContextCard({ store, scope, workspace }) {
    const card = el('section', { className: 'cf-page-card cf-workspace-context' });
    function render(state) {
        if (state.status === 'ready') {
            const details = el('dl', { className: 'cf-workspace-context__details' },
                el('div', {}, el('dt', { text: 'Role' }), el('dd', { text: state.current.role })),
                state.current.timezone && el('div', {}, el('dt', { text: 'Time zone' }), el('dd', { text: state.current.timezone })));
            card.replaceChildren(el('div', { className: 'cf-workspace-context__title' }, el('div', {}, el('p', { className: 'cf-muted', text: 'Active workspace' }), el('h2', { text: state.current.name })),
                el('span', { className: 'cf-shell-status', text: 'Verified' })), details,
                el('a', { className: 'cf-page-link', text: 'View workspaces', attrs: { href: '/organizations' } }));
        } else if (state.status === 'loading') {
            card.replaceChildren(el('h2', { text: 'Active workspace' }), createSpinner({ label: 'Verifying workspace…' }));
        } else {
            card.replaceChildren(el('h2', { text: 'Active workspace' }), el('p', { className: 'cf-muted', text: state.status === 'unavailable' ? 'This workspace could not be verified. Select another one or retry.' : 'Select a workspace to set your working context.' }),
                el('div', { className: 'cf-page-actions' }, el('a', { className: 'cf-button cf-button--primary', text: 'Choose workspace', attrs: { href: '/organizations' } }),
                    state.status === 'unavailable' && createButton({ label: 'Retry selection', variant: 'outline', onClick: () => void workspace.select(state.id, { recheck: true }) })));
        }
    }
    scope.subscribe(store, render, { selector: state => state.workspace, immediate: true });
    return card;
}
