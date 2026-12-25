import { el } from '../../utils/ui-dom.js';
import { createButton, createAlert, setButtonLoading } from '../ui.js';
import { getAuthFeedback } from '../../utils/auth-validation.js';
import { shellIcon } from './shell-icon.js';

export function userDisplayName(user) {
    return [user?.first_name, user?.last_name].filter(Boolean).join(' ').trim() || user?.nickname || user?.email || 'Account';
}
export function userInitials(user) {
    const words = [user?.first_name, user?.last_name].filter(Boolean);
    return (words.length ? words.map(word => Array.from(word.trim())[0] || '').join('') : Array.from(user?.nickname || user?.email || 'A').slice(0, 2).join('')).toUpperCase().slice(0, 4) || 'A';
}

export function createProfileMenu({ store, auth, navigate, scope }) {
    const name = el('span', { className: 'cf-shell-profile__name' });
    const initials = el('span', { className: 'cf-shell-profile__avatar', attrs: { 'aria-hidden': 'true' } });
    const element = el('details', { className: 'cf-shell-popover cf-shell-profile' });
    const trigger = el('summary', { className: 'cf-shell-popover__trigger', attrs: { 'aria-label': 'Account menu' } }, initials, name, shellIcon('chevron'));
    const email = el('p', { className: 'cf-muted cf-shell-profile__email' });
    const fullName = el('strong');
    const feedback = el('div', { attrs: { 'aria-live': 'polite' } });
    const signOut = createButton({ label: 'Sign out', variant: 'ghost', icon: shellIcon('logout') });
    signOut.classList.add('cf-shell-profile__logout');
    scope.subscribe(store, authState => {
        const user = authState.user;
        name.textContent = fullName.textContent = userDisplayName(user);
        initials.textContent = userInitials(user);
        email.textContent = user?.email || '';
    }, { selector: state => state.auth, immediate: true });
    let busy = false;
    scope.listen(signOut, 'click', async () => {
        if (busy || !scope.active()) return;
        feedback.replaceChildren();
        busy = true;
        setButtonLoading(signOut, true);
        try {
            await auth.logout();
            if (scope.active()) await navigate('/login', { replace: true });
        } catch (error) {
            scope.commit(() => feedback.replaceChildren(createAlert({ tone: 'danger', message: getAuthFeedback(error, 'logout').message })));
        } finally { scope.commit(() => { busy = false; setButtonLoading(signOut, false); }); }
    });
    const panel = el('div', { className: 'cf-shell-popover__panel cf-shell-profile__panel' },
        el('div', { className: 'cf-shell-profile__identity' }, fullName, email), feedback, signOut);
    element.append(trigger, panel);
    return { element, trigger, close: ({ focus = false } = {}) => { element.open = false; if (focus) trigger.focus(); } };
}
