import { createInput, createButton, setButtonLoading, createAlert } from '../../components/ui.js';
import { el } from '../../utils/ui-dom.js';
import { AUTH_LIMITS, validateAuthValues, getAuthFeedback } from '../../utils/auth-validation.js';

const FIELD_CONFIG = Object.freeze({
    email: { label: 'Email address', type: 'email', autocomplete: 'email', placeholder: 'you@example.com' },
    nickname: { label: 'Nickname', autocomplete: 'nickname', placeholder: 'Your nickname' },
    first_name: { label: 'First name', autocomplete: 'given-name' },
    last_name: { label: 'Last name', autocomplete: 'family-name' },
    password: { label: 'Password', type: 'password' },
    confirm_password: { label: 'Confirm password', type: 'password', autocomplete: 'new-password' }
});

function passwordToggle(field, scope) {
    const wrapper = el('div', { className: 'cf-auth-password' });
    const button = el('button', { className: 'cf-auth-password__toggle', text: 'Show', attrs: { type: 'button', 'aria-controls': field.control.id, 'aria-label': 'Show ' + (field.control.name === 'confirm_password' ? 'confirmation password' : 'password') } });
    field.control.replaceWith(wrapper);
    wrapper.append(field.control, button);
    scope.listen(button, 'click', () => {
        const show = field.control.type === 'password';
        field.control.type = show ? 'text' : 'password';
        button.textContent = show ? 'Hide' : 'Show';
        button.setAttribute('aria-label', (show ? 'Hide ' : 'Show ') + (field.control.name === 'confirm_password' ? 'confirmation password' : 'password'));
    });
    scope.onCleanup(() => { field.control.type = 'password'; field.control.value = ''; });
    return button;
}

export function createAuthForm({ mode, scope, submit, onSuccess }) {
    const register = mode === 'register';
    const keys = register ? ['first_name', 'last_name', 'nickname', 'email', 'password', 'confirm_password'] : ['email', 'password'];
    const form = el('form', { className: 'cf-auth-form', attrs: { novalidate: true } });
    const feedback = el('div', { className: 'cf-auth-feedback', attrs: { 'aria-live': 'polite' } });
    const fields = {};
    const toggles = [];
    const submitButton = createButton({ label: register ? 'Create account' : 'Sign in', type: 'submit' });
    submitButton.classList.add('cf-auth-submit');
    const names = el('div', { className: 'cf-auth-name-row' });
    let busy = false;

    for (const key of keys) {
        const config = FIELD_CONFIG[key];
        const field = createInput({ ...config, name: key, label: config.label, required: true,
            autocomplete: key === 'password' ? (register ? 'new-password' : 'current-password') : key === 'email' ? 'username' : config.autocomplete,
            maxLength: AUTH_LIMITS[key] });
        fields[key] = field;
        if (config.type === 'password') toggles.push(passwordToggle(field, scope));
        scope.listen(field.control, 'input', () => field.setError(null));
        if (register && ['first_name','last_name'].includes(key)) names.append(field.element);
        else form.append(field.element);
    }
    if (register) form.prepend(names);
    form.prepend(feedback);
    form.append(submitButton);

    function showFeedback(message, fieldErrors = {}) {
        for (const key of keys) fields[key].setError(fieldErrors[key] || null);
        feedback.replaceChildren(message ? createAlert({ message, tone: 'danger' }) : '');
        const first = keys.find(key => fieldErrors[key]);
        if (first) fields[first].control.focus();
        else if (message) {
            feedback.tabIndex = -1;
            feedback.focus({ preventScroll: true });
        }
    }

    function setBusy(value) {
        busy = value;
        form.setAttribute('aria-busy', String(value));
        for (const field of Object.values(fields)) field.setDisabled(value);
        for (const toggle of toggles) toggle.disabled = value;
        setButtonLoading(submitButton, value);
    }

    scope.listen(form, 'submit', async event => {
        event.preventDefault();
        if (busy || !scope.active()) return;
        const raw = Object.fromEntries(keys.map(key => [key, fields[key].control.value]));
        const validation = validateAuthValues(mode, raw);
        if (!validation.valid) { showFeedback('Check the highlighted fields.', validation.errors); return; }
        showFeedback(null);
        setBusy(true);
        try {
            await submit(validation.values);
            if (!scope.active()) return;
            for (const key of keys.filter(key => key.endsWith('password'))) fields[key].control.value = '';
            await onSuccess();
        } catch (error) {
            scope.commit(() => {
                setBusy(false);
                const feedback = getAuthFeedback(error, mode);
                showFeedback(feedback.message, feedback.fields);
            });
        } finally {
            scope.commit(() => setBusy(false));
        }
    });
    return form;
}
