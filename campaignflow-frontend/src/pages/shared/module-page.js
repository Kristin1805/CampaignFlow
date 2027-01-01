import { el } from '../../utils/ui-dom.js';
import { activeNavigation } from '../../config/navigation.js';
import { pageHeading } from '../../components/layouts/page-layout.js';
import { shellIcon } from '../../components/navigation/shell-icon.js';
import { workspaceContextCard } from './workspace-context.js';

export function mount(context) {
    const { root, route } = context;
    const item = activeNavigation(route);
    const label = item?.label || route.title || 'Module';
    root.replaceChildren(el('div', { className: 'cf-page' },
        pageHeading({ title: label, description: item?.description }),
        el('section', { className: 'cf-page-card cf-module-empty' },
            el('span', { className: 'cf-module-empty__icon' }, shellIcon(item?.icon)),
            el('h2', { text: label + ' module' }),
            el('p', { className: 'cf-muted', text: 'This module is not implemented yet.' }),
            el('a', { className: 'cf-button cf-button--outline', text: 'Back to dashboard', attrs: { href: '/' } })),
        workspaceContextCard(context)));
}
