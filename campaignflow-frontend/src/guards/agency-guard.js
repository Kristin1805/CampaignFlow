import { safeReturnPath } from './auth-guard.js';
import { isWorkspaceId } from '../services/organizations.js';

// Setup and selection may only return to real agency-scoped application routes.
export function safeAgencyReturnPath(value, resolve) {
    const path = safeReturnPath(value, resolve);
    const route = resolve(path)?.route;
    return route?.meta?.requiresWorkspace && route.name !== 'workspace-detail' ? path : '/';
}
export function agencyPath(path, next, resolve) {
    const destination = safeAgencyReturnPath(next, resolve);
    return destination === '/' ? path : path + '?' + new URLSearchParams({ next: destination });
}
const failure = result => ({ status: [401,403,404,429,503].includes(result?.code) ? result.code : 503 });
async function directory(context, first = false) {
    const { workspace, scope } = context;
    if (!scope.active()) return null;
    const existing = workspace.getDirectory();
    if (existing.status === 'ready' && (!first || existing.page === 1)) return existing;
    const result = await workspace.load(1);
    return scope.active() && result.status === 'ready' ? workspace.getDirectory() : null;
}
function directoryFailure(context) {
    return { status: context.workspace.getDirectory().error === 'access' ? 403 : 503 };
}
export async function agencyGuard(context) {
    const { workspace, scope, route, params, url, resolve } = context;
    // Legacy detail links are still supported; the server must verify that precise membership.
    if (route.name === 'workspace-detail') {
        if (!isWorkspaceId(params.workspaceId)) return { status: 404 };
        if (!scope.active()) return { status: 503 };
        const result = await workspace.selectFromDetail(params.workspaceId, { notify: false, signal: scope.signal });
        if (!scope.active() || result.status !== 'ready') return failure(result);
        if (!await directory(context)) return directoryFailure(context);
        if (workspace.getDirectory().count === 0) {
            workspace.clear({ notify: false });
            return { status: 403 };
        }
        return true;
    }
    const active = workspace.getCurrent();
    const list = await directory(context, active.status !== 'ready' || workspace.getDirectory().count === 1);
    if (!scope.active() || !list) return directoryFailure(context);
    if (list.count === 0) {
        workspace.clear({ notify: false });
        return { redirect: agencyPath('/agency/setup', url, resolve) };
    }
    const current = workspace.getCurrent();
    if (current.status === 'ready' && (list.count > 1 || list.items[0]?.id === current.id)) return true;
    if (current.status === 'loading') {
        const result = await workspace.select(current.id, { recheck: true, notify: false, signal: scope.signal });
        return scope.active() && result.status === 'ready' ? true : failure(result);
    }
    if (list.count === 1 && list.items.length === 1) {
        const result = await workspace.select(list.items[0].id, { notify: false, signal: scope.signal });
        return scope.active() && result.status === 'ready' ? true : failure(result);
    }
    if (list.count === 1) return { status: 503 };
    return { redirect: agencyPath('/agency/select', url, resolve) };
}
export async function agencySetupGuard(context) {
    const list = await directory(context, true);
    if (!list || !context.scope.active()) return directoryFailure(context);
    if (list.count === 0) { context.workspace.clear({ notify: false }); return true; }
    return { redirect: safeAgencyReturnPath(context.query.get('next'), context.resolve) };
}
export async function agencyChooserGuard(context) {
    const list = await directory(context, true);
    if (!list || !context.scope.active()) return directoryFailure(context);
    const next = safeAgencyReturnPath(context.query.get('next'), context.resolve);
    if (list.count === 0) return { redirect: agencyPath('/agency/setup', next, context.resolve) };
    if (list.count === 1) return { redirect: next };
    return true;
}
export function agencySettingsGuard(context) {
    const verified = context.workspace.getCurrent();
    return verified.status === 'ready' ? { redirect: context.link('workspace-detail', { params: { workspaceId: verified.id } }) } : { status: 403 };
}
