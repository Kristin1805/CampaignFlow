export const INITIAL_AUTH_STATE = Object.freeze({ status: 'initializing', user: null });
const STATUSES = new Set(['initializing', 'authenticated', 'unauthenticated', 'unavailable']);

export function setAuthState(store, { status, user = null }) {
    if (!STATUSES.has(status)) throw new TypeError('Invalid authentication status');
    let identity = null;
    if (status === 'authenticated') {
        if (!user || typeof user.id !== 'string' || !user.id) throw new TypeError('A verified user ID is required');
        // Allow only the fields returned by Django auth/me/. Do not retain credentials.
        identity = { id: user.id, ...Object.fromEntries(['email', 'nickname', 'first_name', 'last_name'].filter(key => typeof user[key] === 'string').map(key => [key, user[key]])) };
    }
    return store.update(previous => {
        const sameUser = status === 'authenticated' && previous.auth.status === 'authenticated' && previous.auth.user?.id === identity.id;
        return {
            ...previous,
            auth: { status, user: identity },
            workspace: sameUser ? previous.workspace : { status: 'unselected', id: null, current: null }
        };
    });
}

export function clearAuthState(store) {
    return setAuthState(store, { status: 'unauthenticated' });
}
