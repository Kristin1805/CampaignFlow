const limits = Object.freeze({ email: 254, nickname: 50, first_name: 150, last_name: 150, password: 1024, confirm_password: 1024 });
const labels = Object.freeze({ email: 'Email', nickname: 'Nickname', first_name: 'First name', last_name: 'Last name', password: 'Password', confirm_password: 'Confirm password' });

export const AUTH_LIMITS = limits;

export function validateAuthValues(mode, raw) {
    const keys = mode === 'register' ? ['email','nickname','first_name','last_name','password','confirm_password'] : ['email','password'];
    const values = {}, errors = {};
    for (const key of keys) {
        const value = typeof raw?.[key] === 'string' ? raw[key] : '';
        values[key] = key.endsWith('password') ? value : value.trim();
        if (!values[key]) errors[key] = labels[key] + ' is required.';
        else if (values[key].length > limits[key]) errors[key] = labels[key] + ' is too long.';
    }
    if (values.email && !errors.email && !/^[^\s@]+@[^\s@]+$/.test(values.email)) errors.email = 'Enter a valid email address.';
    if (mode === 'register' && values.confirm_password && values.password !== values.confirm_password) errors.confirm_password = 'Passwords do not match.';
    const { confirm_password: _, ...payload } = values;
    return { values: payload, errors, valid: Object.keys(errors).length === 0 };
}

function messages(value) {
    const items = Array.isArray(value) ? value : [value];
    return items.filter(entry => typeof entry === 'string').slice(0, 4).map(entry => entry.slice(0, 300)).join(' ');
}

export function getAuthFeedback(error, mode) {
    const status = error?.status;
    if (error?.code === 'session-unknown') return { message: 'Your session could not be verified. Reload and try again.', fields: {} };
    if (error?.code === 'busy') return { message: 'Please wait for the current request to finish.', fields: {} };
    if (error?.code === 'verification' || error?.code === 'different-session') return { message: 'Sign-in could not be verified for this account. Reload to check your session.', fields: {} };
    if (error?.code === 'logout-unknown') return { message: 'Sign-out could not be verified. Check your connection before retrying.', fields: {} };
    if (error?.code === 'registration-unknown') return { message: 'Account creation could not be confirmed. Try signing in before registering again.', fields: {} };
    if (status === 400) {
        const data = error.data && typeof error.data === 'object' ? error.data : {};
        const source = data.errors && typeof data.errors === 'object' ? data.errors : data;
        const fields = {};
        for (const key of Object.keys(labels)) { const text = messages(source[key]); if (text) fields[key] = text; }
        return { fields, message: messages(source.non_field_errors) || messages(data.detail) || (Object.keys(fields).length ? 'Check the highlighted fields.' : 'The submitted data is not valid.') };
    }
    if (status === 401 && mode === 'login') return { message: 'Invalid email or password.', fields: {} };
    if (status === 403) return { message: 'The request could not be authorized or verified. Reload the page and try again.', fields: {} };
    if (status === 429) {
        const seconds = Number(error.retryAfter);
        return { message: Number.isInteger(seconds) && seconds > 0 && seconds <= 3600 ? 'Too many attempts. Try again in ' + seconds + ' seconds.' : 'Too many attempts. Please wait before trying again.', fields: {} };
    }
    if (mode === 'register' && (['timeout','network','aborted','protocol'].includes(error?.kind) || status >= 500)) return { message: 'Account creation could not be confirmed. Try signing in before submitting again.', fields: {} };
    if (['timeout','network','aborted','protocol'].includes(error?.kind) || status >= 500) return { message: 'The service could not be reached. Check the connection and try again.', fields: {} };
    return { message: 'Unable to complete the request. Please try again.', fields: {} };
}
