import { isWorkspaceId, WORKSPACE_ROLES, PAGE_SIZE, workspacePayload } from '../services/organizations.js';

export const DAY_LABELS = Object.freeze(['Mon','Tue','Wed','Thu','Fri','Sat','Sun']);
export const DEFAULT_WORKSPACE = Object.freeze({ name:'', timezone:'Europe/Sofia', working_days:Object.freeze([0,1,2,3,4]), working_hours_per_day:8 });
export const ROLE_OPTIONS = Object.freeze(WORKSPACE_ROLES.map(value => Object.freeze({ value, label:value[0].toUpperCase()+value.slice(1) })));

export function workspacePermissions(role) {
    return { members: ['admin','manager','member'].includes(role), manage: role === 'admin', invitations: role === 'admin' };
}
export function checkedWorkspace(raw, expectedId) {
    if (!raw || !isWorkspaceId(raw.id) || (expectedId !== undefined && raw.id !== expectedId) || !WORKSPACE_ROLES.includes(raw.role)) throw new TypeError('Unexpected workspace');
    return { id:raw.id, role:raw.role, ...workspacePayload(raw) };
}
export function checkedMember(raw, workspaceId) {
    if (!raw || raw.workspace_id !== workspaceId || !isWorkspaceId(raw.id) || !isWorkspaceId(raw.user_id) || !WORKSPACE_ROLES.includes(raw.role)) throw new TypeError('Unexpected member');
    return { id:raw.id, workspace_id:workspaceId, user_id:raw.user_id, role:raw.role, created_at:typeof raw.created_at === 'string' ? raw.created_at : '' };
}
export function checkedInvitation(raw, workspaceId) {
    if (!raw || raw.workspace_id !== workspaceId || !isWorkspaceId(raw.id) || typeof raw.email !== 'string' || raw.email.length > 254 ||
        !WORKSPACE_ROLES.includes(raw.role) || !['pending','accepted','revoked'].includes(raw.status)) throw new TypeError('Unexpected invitation');
    return { id:raw.id, workspace_id:workspaceId, email:raw.email, role:raw.role, status:raw.status, expires_at:typeof raw.expires_at === 'string' ? raw.expires_at : '', created_at:typeof raw.created_at === 'string' ? raw.created_at : '' };
}
export function scopedPage(raw, workspaceId, page, parse) {
    if (!isWorkspaceId(workspaceId) || !Number.isSafeInteger(page) || page < 1 || !raw || !Number.isSafeInteger(raw.count) || raw.count < 0 || !Array.isArray(raw.results) ||
        raw.results.length > PAGE_SIZE || raw.results.length > raw.count || (raw.next !== null && typeof raw.next !== 'string') || (raw.previous !== null && typeof raw.previous !== 'string')) throw new TypeError('Invalid paginated response');
    const rows = raw.results.map(item => parse(item, workspaceId));
    if (new Set(rows.map(item=>item.id)).size !== rows.length) throw new TypeError('Duplicate IDs');
    return { rows, count:raw.count, page, next:raw.next !== null, previous:page > 1 && raw.previous !== null };
}
export function dateLabel(raw) {
    const date = new Date(raw);
    return Number.isNaN(date.getTime()) || !raw ? '—' : new Intl.DateTimeFormat(undefined,{dateStyle:'medium'}).format(date);
}

export function organizationError(error, { mutation = false, fields = [] } = {}) {
    const status = error?.status;
    const uncertain = mutation && (['network','timeout','aborted','protocol'].includes(error?.kind) || status >= 500 || !status);
    if (uncertain) return { message:'The change could not be confirmed. Refresh and check the result before retrying.', fields:{}, uncertain:true };
    const fallback = status === 403 ? 'You do not have permission to perform this action, or the request could not be verified.' :
        status === 404 ? 'This resource is unavailable or you no longer have access.' :
        status === 401 ? 'Your session has expired. Sign in again.' :
        status === 429 ? 'Too many requests. Wait before trying again.' :
        status === 400 ? 'Check the submitted information.' : 'The request could not be completed. Try again.';
    const messages = value => (Array.isArray(value) ? value : [value]).filter(item=>typeof item === 'string').slice(0,3).map(item=>item.slice(0,300)).join(' ');
    const data = status === 400 && error.data && typeof error.data === 'object' ? error.data : {};
    const fieldErrors = Object.fromEntries(fields.map(key=>[key,messages(data[key])]).filter(([,value])=>value));
    const message = messages(data.non_field_errors) || messages(data.member) || messages(data.invitation) || fallback;
    // Do not display arbitrary 403/404 details or 500/debug bodies. A known last-admin denial is safe to present.
    const knownDenial = status === 403 && error.data?.detail === 'The last workspace admin cannot be removed.' ? error.data.detail : null;
    return { message:knownDenial || message, fields:fieldErrors, uncertain:false };
}
