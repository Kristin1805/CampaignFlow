export const INITIAL_WORKSPACE_STATE = Object.freeze({ status: 'unselected', id: null, current: null });
let nextSelection = 0;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export function clearWorkspaceState(store) {
    return store.patch({ workspace: INITIAL_WORKSPACE_STATE });
}

export function setWorkspaceLoading(store, id) {
    if (typeof id !== 'string' || !UUID.test(id)) throw new TypeError('Invalid workspace UUID');
    if (store.getState().auth.status !== 'authenticated') throw new Error('Authenticated user required');
    // Do not retain the old workspace while verifying another one.
    const context = Object.freeze({ userId: store.getState().auth.user.id, workspaceId: id, selectionId: ++nextSelection });
    store.patch({ workspace: { status: 'loading', id, current: null, selectionId: context.selectionId } });
    return context;
}

export function setWorkspaceReady(store, verifiedWorkspace, { userId, workspaceId, selectionId } = {}) {
    const { auth, workspace } = store.getState();
    if (auth.status !== 'authenticated' || auth.user.id !== userId || workspace.status !== 'loading' || workspace.selectionId !== selectionId || workspace.id !== workspaceId || verifiedWorkspace?.id !== workspaceId || typeof verifiedWorkspace.name !== 'string' || !UUID.test(workspaceId)) return false;
    if (!['admin', 'manager', 'member', 'guest'].includes(verifiedWorkspace.role)) throw new TypeError('Invalid workspace role');
    const current = { id: workspaceId, name: verifiedWorkspace.name, role: verifiedWorkspace.role };
    if (typeof verifiedWorkspace.timezone === 'string') current.timezone = verifiedWorkspace.timezone;
    if (Array.isArray(verifiedWorkspace.working_days)) current.working_days = verifiedWorkspace.working_days;
    if (Number.isFinite(verifiedWorkspace.working_hours_per_day)) current.working_hours_per_day = verifiedWorkspace.working_hours_per_day;
    store.patch({ workspace: { status: 'ready', id: workspaceId, current } });
    return true;
}

export function setWorkspaceUnavailable(store, { userId, workspaceId, selectionId } = {}) {
    const { auth, workspace } = store.getState();
    if (auth.status !== 'authenticated' || auth.user.id !== userId || workspace.id !== workspaceId || workspace.status !== 'loading' || workspace.selectionId !== selectionId) return false;
    store.patch({ workspace: { status: 'unavailable', id: workspaceId, current: null } });
    return true;
}
