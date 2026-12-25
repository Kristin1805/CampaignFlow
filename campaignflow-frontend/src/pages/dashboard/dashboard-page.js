import { el } from '../../utils/ui-dom.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { workspaceContextCard } from '../shared/workspace-context.js';
import { navigationItem } from '../../config/navigation.js';
import { shellIcon } from '../../components/navigation/shell-icon.js';

export function mount(context) {
    const { root, store } = context;
    const user = store.getState().auth.user;
    const quick = ['campaigns', 'tasks', 'calendar', 'approvals'].map(name => {
        const item = navigationItem(name);
        return el('a', { className: 'cf-quick-link', attrs: { href: item.path } },
            el('span', { className: 'cf-quick-link__icon' }, shellIcon(item.icon)),
            el('span', { className: 'cf-quick-link__copy' }, el('strong', { text: item.label }), el('span', { text: item.description || 'View campaign workspace.' })),
            shellIcon('arrow'));
    });
    root.replaceChildren(el('div', { className: 'cf-page' },
        pageHeading({ title: 'Dashboard', description: 'Welcome back, ' + (user.first_name || user.nickname || 'there') + '.' }),
        el('div', { className: 'cf-dashboard-grid' }, workspaceContextCard(context),
            el('section', { className: 'cf-page-card cf-quick-card' }, el('h2', { text: 'Quick navigation' }), el('div', { className: 'cf-quick-grid' }, quick)))));
}
