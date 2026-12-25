import { isWorkspaceId } from '../services/organizations.js';

export const CLIENT_PAGE_SIZE = 20;
export const CLIENT_NAME_LIMIT = 255;
const VIEW_ROLES = new Set(['admin', 'manager', 'member']);
const MANAGE_ROLES = new Set(['admin', 'manager']);
const ARCHIVE_BLOCKERS = new Set([
    'Archive active campaigns before archiving this client.',
    'Resolve active approval requests before archiving this client.'
]);

export function clientPermissions(role) {
    return { view: VIEW_ROLES.has(role), manage: MANAGE_ROLES.has(role) };
}

// Capture only the verified tenant and identity, never an arbitrary URL or browser preference.
export function captureClientContext(state) {
    const { auth, workspace } = state || {};
    const current = workspace?.current;
    if (auth?.status !== 'authenticated' || typeof auth.user?.id !== 'string' || !auth.user.id ||
        workspace?.status !== 'ready' || !isWorkspaceId(workspace.id) || current?.id !== workspace.id ||
        !clientPermissions(current.role).view) return null;
    return Object.freeze({ userId: auth.user.id, workspaceId: workspace.id, role: current.role, canManage: clientPermissions(current.role).manage });
}

export function matchesClientContext(snapshot, state) {
    const current = captureClientContext(state);
    return Boolean(snapshot && current && current.userId === snapshot.userId && current.workspaceId === snapshot.workspaceId && current.role === snapshot.role);
}

export function clientPayload(values) {
    if (!values || typeof values !== 'object' || Array.isArray(values) || Object.keys(values).some(key => !['name', 'description'].includes(key))) throw new TypeError('Invalid client fields');
    const name = typeof values.name === 'string' ? values.name.trim() : '';
    const description = values.description === undefined ? '' : values.description;
    if (!name || [...name].length > CLIENT_NAME_LIMIT || typeof description !== 'string') throw new TypeError('Invalid client data');
    return { name, description: description.trim() };
}

function date(value) {
    return typeof value === 'string' && value.length <= 64 && Number.isFinite(Date.parse(value));
}
export function checkedClient(raw, workspaceId, clientId) {
    if (!isWorkspaceId(workspaceId) || !raw || raw.workspace_id !== workspaceId || !isWorkspaceId(raw.id) ||
        (clientId !== undefined && raw.id !== clientId) || typeof raw.name !== 'string' || !raw.name.trim() ||
        [...raw.name].length > CLIENT_NAME_LIMIT || typeof raw.description !== 'string' || typeof raw.is_archived !== 'boolean' ||
        !date(raw.created_at) || !date(raw.updated_at) || (raw.is_archived ? !date(raw.archived_at) : raw.archived_at !== null)) {
        throw new TypeError('Invalid or out-of-scope client response');
    }
    return { id: raw.id, workspace_id: raw.workspace_id, name: raw.name, description: raw.description,
        is_archived: raw.is_archived, archived_at: raw.archived_at, created_at: raw.created_at, updated_at: raw.updated_at };
}

export const normalizeClientSearch = value => Array.from(String(value || '').trim()).slice(0, CLIENT_NAME_LIMIT).join('');

export function readClientFilters(query = new URLSearchParams()) {
    const rawPage = query.get('page');
    const page = rawPage && /^[1-9]\d*$/.test(rawPage) ? Number(rawPage) : 1;
    return {
        search: normalizeClientSearch(query.get('search')),
        includeArchived: ['1', 'true'].includes(query.get('include_archived')),
        page: Number.isSafeInteger(page) && page >= 1 ? page : 1
    };
}

export function clientFilterQuery({ search = '', includeArchived = false, page = 1 } = {}) {
    const query = {};
    if (search.trim()) query.search = normalizeClientSearch(search);
    if (includeArchived) query.include_archived = '1';
    if (Number.isSafeInteger(page) && page > 1) query.page = String(page);
    return query;
}

export function checkedClientPage(raw, workspaceId, { page = 1, includeArchived = false } = {}) {
    if (!isWorkspaceId(workspaceId) || !Number.isSafeInteger(page) || page < 1 || typeof includeArchived !== 'boolean' || !raw ||
        !Number.isSafeInteger(raw.count) || raw.count < 0 || !Array.isArray(raw.results) ||
        raw.results.length > CLIENT_PAGE_SIZE || raw.results.length > raw.count ||
        (raw.next !== null && typeof raw.next !== 'string') || (raw.previous !== null && typeof raw.previous !== 'string')) throw new TypeError('Invalid client page');
    const rows = raw.results.map(item => checkedClient(item, workspaceId));
    if (new Set(rows.map(item => item.id)).size !== rows.length || (!includeArchived && rows.some(item => item.is_archived))) throw new TypeError('Unexpected client page contents');
    // Never use pagination URLs from the response as request destinations.
    return { rows, count: raw.count, page, hasNext: raw.next !== null && page < Number.MAX_SAFE_INTEGER,
        hasPrevious: raw.previous !== null && page > 1 };
}

export function clientDateLabel(value) {
    return date(value) ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value)) : '—';
}

const messages = value => (Array.isArray(value) ? value : [value]).filter(item => typeof item === 'string').slice(0, 3).map(item => item.slice(0, 300));
export function clientError(error, { mutation = false, list = false } = {}) {
    const status = error?.status;
    const uncertain = mutation && (!status || status >= 500 || ['aborted', 'network', 'timeout', 'protocol'].includes(error?.kind));
    if (uncertain) return { message: 'The change could not be confirmed. Check the current client data before retrying.', fields: {}, uncertain: true };
    let message = status === 401 ? 'Your session has expired. Sign in again.' : status === 403 ? 'You do not have permission to perform this action, or the request could not be verified.' :
        status === 404 ? (list ? 'This page or agency is no longer available. Return to the first page.' : 'This client is unavailable or you no longer have access.') :
        status === 429 ? 'Too many requests. Wait before trying again.' : status === 400 ? 'Check the submitted information.' : 'Client data could not be loaded or updated. Try again.';
    const fields = {};
    if (status === 400) {
        const data = error.data;
        for (const key of ['name', 'description']) {
            const value = messages(data?.[key]).join(' ');
            if (value) fields[key] = value;
        }
        const known = [...messages(data), ...messages(data?.detail), ...messages(data?.non_field_errors)].find(text => ARCHIVE_BLOCKERS.has(text));
        if (known) message = known;
    }
    return { message, fields, uncertain: false };
}
