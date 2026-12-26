// Temporary session action for the legacy CF-012 pages until the complete CF-FE-004 shell.
import { createAlert, createButton, setButtonLoading } from '../ui.js';
import { el } from '../../utils/ui-dom.js';
import { getAuthFeedback } from '../../utils/auth-validation.js';

export function createSessionStatus({ auth, scope, navigate, store }) {
    const name = el('span', { className: 'cf-session-status__name' });
    const feedback = el('div', { attrs: { 'aria-live': 'polite' } });
    const button = createButton({ label: 'Sign out', variant: 'outline' });
    let busy = false;
    function update(state) {
        const user = state.user;
        name.textContent = user ? 'Signed in as ' + (user.nickname || user.first_name || user.email) : '';
    }
    scope.subscribe(store, update, { selector: state => state.auth, immediate: true });
    scope.listen(button, 'click', async () => {
        if (busy || !scope.active()) return;
        busy = true;
        feedback.replaceChildren();
        setButtonLoading(button, true);
        try {
            await auth.logout();
            if (scope.active()) await navigate('/login', { replace: true });
        } catch (error) {
            scope.commit(() => feedback.replaceChildren(createAlert({ message: getAuthFeedback(error, 'logout').message, tone: 'danger' })));
        } finally { scope.commit(() => {busy = false; setButtonLoading(button, false);}); }
    });
    return el('div', { className: 'cf-session-status-container' }, el('div', { className: 'cf-session-status' }, name, button), feedback);
}
