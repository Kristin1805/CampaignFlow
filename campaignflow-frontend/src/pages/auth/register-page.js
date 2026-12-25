import { createAuthLayout } from '../../components/layouts/auth-layout.js';
import { el } from '../../utils/ui-dom.js';
import { createAuthForm } from './auth-form.js';
import { loginPath, safeReturnPath } from '../../guards/auth-guard.js';

export function mount(context) {
    const { root, query, resolve, auth, navigate, scope } = context;
    const next = safeReturnPath(query.get('next'), resolve);
    const form = createAuthForm({
        mode: 'register', scope,
        submit: values => auth.register(values),
        onSuccess: () => navigate(loginPath(next, resolve, { registered: true }), { replace: true })
    });
    const footer = el('p', {}, 'Already have an account? ', el('a', { text: 'Sign in', attrs: { href: loginPath(next, resolve) } }));
    root.replaceChildren(createAuthLayout({ title: 'Create your account', description: 'Get started with CampaignFlow.', content: form, footer, wide: true }));
}
