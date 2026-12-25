import { createAuthLayout } from '../../components/layouts/auth-layout.js';
import { createAlert } from '../../components/ui.js';
import { el } from '../../utils/ui-dom.js';
import { createAuthForm } from './auth-form.js';
import { registerPath, safeReturnPath } from '../../guards/auth-guard.js';

export function mount(context) {
    const { root, query, resolve, auth, navigate, scope } = context;
    const next = safeReturnPath(query.get('next'), resolve);
    const form = createAuthForm({
        mode: 'login', scope,
        submit: values => auth.login(values),
        onSuccess: () => navigate(next, { replace: true })
    });
    const content = el('div', { className: 'cf-auth-body' },
        query.get('registered') === '1' ? createAlert({ title: 'Account created', message: 'You can now sign in.', tone: 'success' }) : null,
        form);
    const footer = el('p', {}, 'New to CampaignFlow? ', el('a', { text: 'Create an account', attrs: { href: registerPath(next, resolve) } }));
    root.replaceChildren(createAuthLayout({ title: 'Welcome back', description: 'Sign in to your CampaignFlow account.', content, footer }));
}
