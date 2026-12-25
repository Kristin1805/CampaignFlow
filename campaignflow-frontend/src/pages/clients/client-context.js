import { createPageScope } from '../../core/page-lifecycle.js';
import { captureClientContext, matchesClientContext } from '../../utils/client-data.js';
import { createAlert, createButton } from '../../components/ui.js';

// Cancel requests and discard rendered data immediately if the verified role, user or agency changes.
// This complements the application router's existing context-refresh behavior.
export function bindClientContext(context, { manage = false } = {}) {
    const { store, scope: parent, root, refresh } = context;
    const identity = captureClientContext(store.getState());
    if (!identity || (manage && !identity.canManage)) throw Object.assign(new Error('Client access denied'), { status: 403 });
    const scope = createPageScope();
    parent.onCleanup(() => scope.dispose());
    const active = () => scope.active() && parent.active() && matchesClientContext(identity, store.getState());
    scope.subscribe(store, () => {
        if (active()) return;
        scope.dispose();
        if (parent.active()) root.replaceChildren(createAlert({ tone: 'warning', message: 'Your agency access has changed. Reload this page.' }), createButton({ label: 'Reload page', variant: 'outline', onClick: () => void refresh() }));
    });
    return Object.freeze({ ...identity, scope, active });
}
