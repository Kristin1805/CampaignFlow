import { createPageScope } from '../core/page-lifecycle.js';
import { createAlert, createButton } from '../components/ui.js';

// Common lifecycle for agency-bound modules. A change of verified identity invalidates the page.
export function bindScopedAgencyPage(context, { capture, matches, manage = false, feature = 'Agency' }) {
    const { store, scope: parent, root, refresh } = context;
    const identity = capture(store.getState());
    if (!identity || (manage && !identity.canManage)) throw Object.assign(new Error(feature + ' access denied'), { status: 403 });
    const scope = createPageScope();
    parent.onCleanup(() => scope.dispose());
    const active = () => scope.active() && parent.active() && matches(identity, store.getState());
    scope.subscribe(store, () => {
        if (active()) return;
        scope.dispose();
        if (parent.active()) root.replaceChildren(createAlert({ tone: 'warning', message: 'Your agency access has changed. Reload this page.' }), createButton({ label: 'Reload page', variant: 'outline', onClick: () => void refresh() }));
    });
    return Object.freeze({ ...identity, scope, active });
}
