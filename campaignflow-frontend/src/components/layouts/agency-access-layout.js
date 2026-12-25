import { el } from '../../utils/ui-dom.js';
import { createAlert, createButton, setButtonLoading } from '../ui.js';
import { getAuthFeedback } from '../../utils/auth-validation.js';

export function createAgencyAccessLayout(context, { title, description, content, footer }) {
    const { scope, store, auth, navigate } = context;
    const feedback = el('div', { attrs: { 'aria-live': 'polite' } });
    const signOut = createButton({ label: 'Sign out', variant: 'ghost' });
    let busy = false;
    scope.listen(signOut, 'click', async () => {
        if (busy || !scope.active()) return;
        busy = true;
        setButtonLoading(signOut, true);
        feedback.replaceChildren();
        try {
            await auth.logout();
            if (scope.active()) await navigate('/login', { replace: true });
        } catch (error) {
            scope.commit(() => feedback.replaceChildren(createAlert({ tone: 'danger', message: getAuthFeedback(error, 'logout').message })));
        } finally { scope.commit(() => { busy = false; setButtonLoading(signOut, false); }); }
    });
    const brand = el('div', { className: 'cf-agency-brand' }, el('span', { className: 'cf-auth-brand__mark', text: 'C', attrs: { 'aria-hidden': 'true' } }), el('strong', { text: 'CampaignFlow' }));
    const account = el('div', { className: 'cf-agency-account' }, el('span', { className: 'cf-muted', text: store.getState().auth.user.email }), signOut);
    return el('main', { className: 'cf-agency-access' },
        el('header', { className: 'cf-agency-access__header' }, brand, account),
        el('section', { className: 'cf-agency-access__panel' },
            el('h1', { text: title }), el('p', { className: 'cf-muted cf-agency-access__description', text: description }), feedback, content,
            footer && el('footer', { className: 'cf-agency-access__footer' }, footer)));
}
