import api from './api.js';
import { workspacePath } from './workspaces.js';

export const WORKSPACE_ROLES = Object.freeze(['admin','manager','member','guest']);
export const PAGE_SIZE = 20;
export const UUID_PATTERN = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i;
export const INVITATION_TOKEN_PATTERN = /^[A-Za-z0-9_-]{43}$/;

export const isWorkspaceId = id => typeof id === 'string' && UUID_PATTERN.test(id);
export function requireId(id) { if (!isWorkspaceId(id)) throw new TypeError('Invalid UUID'); return id; }
export function requireRole(role) { if (!WORKSPACE_ROLES.includes(role)) throw new TypeError('Invalid workspace role'); return role; }
const memberPath = (workspaceId, memberId) => workspacePath(workspaceId) + 'members/' + requireId(memberId) + '/';
const invitationPath = (workspaceId, invitationId) => workspacePath(workspaceId) + 'invitations/' + requireId(invitationId) + '/';
const pageQuery = (page = 1) => {
    if (!Number.isSafeInteger(page) || page < 1) throw new TypeError('Invalid page number');
    return { page, page_size: PAGE_SIZE };
};

export function workspacePayload(data) {
    const name = typeof data?.name === 'string' ? data.name.trim() : '';
    const timezone = typeof data?.timezone === 'string' ? data.timezone.trim() : '';
    const days = data?.working_days;
    const hours = data?.working_hours_per_day;
    if (!name || name.length > 150 || !timezone || timezone.length > 64 || !Array.isArray(days) || !days.length || days.length > 7 ||
        new Set(days).size !== days.length || days.some(day => !Number.isInteger(day) || day < 0 || day > 6) ||
        !Number.isInteger(hours) || hours < 1 || hours > 24) throw new TypeError('Invalid workspace fields');
    return { name, timezone, working_days: [...days].sort((a,b) => a-b), working_hours_per_day: hours };
}
export function invitePayload(data) {
    const email = typeof data?.email === 'string' ? data.email.trim() : '';
    if (!email || email.length > 254 || !/^[^\s@]+@[^\s@]+$/.test(email)) throw new TypeError('Invalid email');
    return { email, role: requireRole(data.role) };
}

export function createOrganizationApi(client = api) {
    return Object.freeze({
        create: (data, options) => client.post('workspaces/', workspacePayload(data), options),
        detail: (id, options) => client.get(workspacePath(id), options),
        update: (id, data, options) => client.patch(workspacePath(id), workspacePayload(data), options),
        members: (id, page, options) => client.get(workspacePath(id) + 'members/', { ...options, query: pageQuery(page) }),
        updateRole: (id, member, role, options) => client.patch(memberPath(id, member), { role: requireRole(role) }, options),
        removeMember: (id, member, options) => client.delete(memberPath(id, member), options),
        invitations: (id, page, options) => client.get(workspacePath(id) + 'invitations/', { ...options, query: pageQuery(page) }),
        invite: (id, data, options) => client.post(workspacePath(id) + 'invitations/', invitePayload(data), options),
        revoke: (id, invitation, options) => client.delete(invitationPath(id, invitation), options),
        accept: (token, options) => {
            if (typeof token !== 'string' || !INVITATION_TOKEN_PATTERN.test(token)) throw new TypeError('Invalid invitation code');
            return client.post('workspace-invitations/' + token + '/accept/', undefined, options);
        }
    });
}
export const organizationApi = createOrganizationApi();
