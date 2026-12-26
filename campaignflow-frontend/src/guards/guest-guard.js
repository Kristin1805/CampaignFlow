import { safeReturnPath } from './auth-guard.js';

export async function guestGuard(context) {
    const status = (await context.auth.ensureSession()).status;
    if (status === 'unauthenticated') return true;
    if (status === 'authenticated') return { redirect: safeReturnPath(context.query.get('next'), context.resolve) };
    return { status: 503 };
}
