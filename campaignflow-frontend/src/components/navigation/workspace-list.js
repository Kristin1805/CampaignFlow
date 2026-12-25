import { el } from '../../utils/ui-dom.js';
import { createButton, createSpinner, createAlert } from '../ui.js';

export function createWorkspaceList({ store, workspace, scope, compact = false, onSelect = () => {}, selectAgency, showDetails = true }) {
    const element = el('div', { className: 'cf-workspace-list' + (compact ? ' cf-workspace-list--compact' : '') });
    function render() {
        const directory = workspace.getDirectory();
        const active = workspace.getCurrent();
        if (directory.status === 'idle' || directory.status === 'loading') {
            element.replaceChildren(createSpinner({ label: 'Loading agencies…' }));
            return;
        }
        if (directory.status === 'error') {
            element.replaceChildren(createAlert({ tone: 'danger', message: directory.error === 'access' ? 'Agency access could not be verified.' : 'Agencies could not be loaded.' }),
                createButton({ label: 'Retry', variant: 'outline', onClick: () => void workspace.load(1, { force: true }) }));
            return;
        }
        if (!directory.items.length) {
            element.replaceChildren(el('p', { className: 'cf-muted', text: 'No agencies available.' }),
                createButton({ label: 'Refresh agencies', variant: 'outline', onClick: () => void workspace.load(1, { force: true }) }));
            return;
        }
        const list = el('ul', { className: 'cf-workspace-list__items' });
        for (const item of directory.items) {
            const selected = active.status === 'ready' && active.id === item.id;
            const pending = active.status === 'loading' && active.id === item.id;
            const button = el('button', { className: 'cf-workspace-option', attrs: { type: 'button', 'aria-pressed': String(selected), disabled: pending || (!selectAgency && selected) || active.status === 'loading' } },
                el('span', { className: 'cf-workspace-option__mark', text: item.name.trim().slice(0, 1).toUpperCase(), attrs: { 'aria-hidden': 'true' } }),
                el('span', { className: 'cf-workspace-option__body' },
                    el('strong', { text: item.name }), el('span', { text: item.role })),
                el('span', { className: 'cf-workspace-option__status', text: selected ? (selectAgency ? 'Continue' : 'Selected') : pending ? 'Checking…' : 'Select' }));
            // The detached list is collected on redraw; no document-level listener per item.
            button.addEventListener('click', () => { if (scope.active()) { onSelect(); void (selectAgency ? selectAgency(item.id) : workspace.select(item.id)); } });
            list.append(el('li', {className: compact ? null : 'cf-org-directory-row'}, button,
                !compact && showDetails && el('a',{className:'cf-button cf-button--outline cf-org-open-workspace',text:'Details',attrs:{href:'/organizations/'+item.id,'aria-label':'View details for '+item.name}})));
        }
        const pagination = el('div', { className: 'cf-workspace-list__pagination' },
            createButton({ label: 'Previous', variant: 'ghost', disabled: !directory.hasPrevious, onClick: () => void workspace.load(directory.page - 1) }),
            el('span', { className: 'cf-muted', text: 'Page ' + directory.page }),
            createButton({ label: 'Next', variant: 'ghost', disabled: !directory.hasNext, onClick: () => void workspace.load(directory.page + 1) }));
        element.replaceChildren(list, pagination);
    }
    scope.subscribe(store, render, { selector: state => state.workspaceDirectory });
    scope.subscribe(store, render, { selector: state => state.workspace });
    render();
    return element;
}
