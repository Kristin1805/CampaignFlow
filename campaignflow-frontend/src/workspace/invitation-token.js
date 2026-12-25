import { INVITATION_TOKEN_PATTERN } from '../services/organizations.js';
let pending = null;

export function parseInvitationToken(value) {
    if (typeof value !== 'string') return null;
    const trimmed = value.trim();
    return INVITATION_TOKEN_PATTERN.test(trimmed) ? trimmed : null;
}

export function captureInvitationToken(value) { pending = parseInvitationToken(value); return Boolean(pending); }
export function peekInvitationToken() { return pending; }
export function clearInvitationToken() { pending = null; }

// The emailed path contains a secret. Remove it before the auth router can put it in a next query.
export function scrubInvitationLocation(location, history) {
    const path = location.pathname;
    const match = /^\/invitations\/([^/]+)\/?$/.exec(path);
    if (!match || match[1] === 'accept') return false;
    captureInvitationToken(match[1]);
    history.replaceState(null, '', '/invitations/accept');
    return true;
}
