import { setAuthState } from '../state/auth-state.js';

export class AuthFlowError extends Error {
    constructor(code, message) { super(message); this.name = 'AuthFlowError'; this.code = code; }
}

const unavailable = () => ({ status: 'unavailable', user: null });
const anonymous = () => ({ status: 'unauthenticated', user: null });
const validUser = user => user && typeof user.id === 'string' && Boolean(user.id) && typeof user.email === 'string' && Boolean(user.email);
const ambiguous = error => ['network', 'timeout', 'aborted', 'protocol'].includes(error?.kind) || error?.status >= 500 || !Number.isInteger(error?.status);

export function createAuthController({ store, api, advanceGeneration = () => {}, onExternalChange = () => {}, onMutationSuccess = () => {} }) {
    if (!store || !api) throw new TypeError('Auth controller requires a store and API');
    let read = null;
    let mutation = null;
    let disposed = false;
    const state = () => store.getState().auth;

    function ensureActive() {
        if (disposed) throw new AuthFlowError('disposed', 'Authentication is no longer active.');
    }

    function publish(next, external = false) {
        if (disposed) return state();
        const previous = state();
        const changed = previous.status !== next.status || (previous.user?.id || null) !== (next.user?.id || null);
        if (changed) advanceGeneration();
        setAuthState(store, next);
        if (external && changed) {
            try { onExternalChange(state(), previous); } catch { /* safe diagnostics only */ }
        }
        return state();
    }

    function cancelRead() {
        const job = read;
        read = null;
        job?.controller.abort();
    }

    async function readSession(signal) {
        try {
            const user = await api.me({ signal });
            if (signal.aborted) throw new AuthFlowError('cancelled', 'Session check cancelled.');
            return validUser(user) ? { status: 'authenticated', user } : unavailable();
        } catch (error) {
            if (signal.aborted) throw new AuthFlowError('cancelled', 'Session check cancelled.');
            // CampaignFlowSessionAuthentication provides authenticate_header -> anonymous 401.
            // A 403 can be permission or CSRF related, so never interpret it as logout.
            return error?.status === 401 ? anonymous() : unavailable();
        }
    }

    function verify({ force = false, external = false } = {}) {
        if (disposed) return Promise.resolve(state());
        if (mutation) {
            const pending = mutation.promise;
            return pending.then(() => force ? verify({ force, external }) : state(), () => force ? verify({ force, external }) : state());
        }
        if (read) { read.external ||= external; return read.promise; }
        if (!force && ['authenticated', 'unauthenticated'].includes(state().status)) return Promise.resolve(state());
        if (force) advanceGeneration();
        const job = { controller: new AbortController(), external, promise: null };
        read = job;
        job.promise = Promise.resolve().then(async () => {
            try {
                const next = await readSession(job.controller.signal);
                return read === job && !disposed ? publish(next, job.external) : state();
            } catch (error) {
                if (read === job && !disposed) return publish(unavailable(), job.external);
                return state();
            } finally { if (read === job) read = null; }
        });
        return job.promise;
    }

    function beginMutation(name, handler) {
        if (disposed) return Promise.reject(new AuthFlowError('disposed', 'Authentication is no longer active.'));
        if (mutation) return Promise.reject(new AuthFlowError('busy', 'An authentication request is already in progress.'));
        cancelRead();
        advanceGeneration(); // older protected API requests cannot invalidate a new session
        const job = { controller: new AbortController(), name, promise: null };
        mutation = job;
        job.promise = Promise.resolve().then(async () => {
            ensureActive();
            return handler(job.controller.signal);
        }).finally(() => { if (mutation === job) mutation = null; });
        return job.promise;
    }

    async function checkGuest(signal) {
        if (['initializing', 'unavailable'].includes(state().status)) {
            const next = await readSession(signal);
            ensureActive();
            publish(next);
        }
        if (state().status !== 'unauthenticated') throw new AuthFlowError('session-unknown', 'Check your session before continuing.');
    }

    function notifyMutation(name) {
        try { onMutationSuccess(name); } catch { /* no credentials or user details are sent */ }
    }

    function login(credentials) {
        return beginMutation('login', async signal => {
            await checkGuest(signal);
            let response;
            try {
                response = await api.login({ email: credentials.email, password: credentials.password }, { signal });
            } catch (error) {
                ensureActive();
                if (ambiguous(error)) {
                    const next = await readSession(signal);
                    ensureActive();
                    const verified = publish(next);
                    if (verified.status === 'authenticated') {
                        // Only accept a reconciled session matching the supplied account.
                        if (verified.user.email.toLowerCase() === credentials.email.toLowerCase()) {
                            notifyMutation('login');
                            return verified.user;
                        }
                        notifyMutation('login');
                        throw new AuthFlowError('different-session', 'Another account is signed in. Reload to continue with the verified session.');
                    }
                }
                throw error;
            }
            ensureActive();
            const next = await readSession(signal);
            ensureActive();
            const verified = publish(next);
            if (verified.status === 'authenticated') notifyMutation('login');
            if (!validUser(response) || verified.status !== 'authenticated' || verified.user.id !== response.id) {
                throw new AuthFlowError('verification', 'Sign-in could not be verified. Reload the page and check your session.');
            }
            return verified.user;
        });
    }

    function register(values) {
        return beginMutation('register', async signal => {
            await checkGuest(signal);
            const payload = {
                email: values.email, nickname: values.nickname,
                first_name: values.first_name, last_name: values.last_name, password: values.password
            };
            const created = await api.register(payload, { signal });
            ensureActive();
            if (!validUser(created)) throw new AuthFlowError('registration-unknown', 'Account creation could not be confirmed. Try signing in before registering again.');
            // Current backend registration creates an account but does NOT establish a session.
            return true;
        });
    }

    function logout() {
        return beginMutation('logout', async signal => {
            if (state().status !== 'authenticated') throw new AuthFlowError('session-unknown', 'No verified session is available.');
            try {
                await api.logout({ signal });
            } catch (error) {
                ensureActive();
                if (error?.status === 401) { publish(anonymous()); notifyMutation('logout'); return true; }
                if (ambiguous(error)) {
                    const next = await readSession(signal);
                    ensureActive();
                    if (next.status === 'unauthenticated') { publish(next); notifyMutation('logout'); return true; }
                    // If reconciliation fails, hide private data but never claim logout succeeded.
                    publish(next, true);
                    if (next.status === 'unavailable') throw new AuthFlowError('logout-unknown', 'Sign-out could not be verified. Check your connection and try again.');
                }
                throw error;
            }
            ensureActive();
            publish(anonymous());
            notifyMutation('logout');
            return true;
        });
    }

    function protectedUnauthorized() {
        if (disposed || mutation || state().status !== 'authenticated') return false;
        cancelRead();
        publish(anonymous(), true);
        return true;
    }

    function dispose() {
        if (disposed) return;
        disposed = true;
        cancelRead();
        mutation?.controller.abort();
        advanceGeneration();
    }

    return Object.freeze({ getState: state, ensureSession: () => verify(), revalidate: () => verify({ force: true, external: true }), login, register, logout, protectedUnauthorized, dispose });
}
