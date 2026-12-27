import { captureClientContext } from '../utils/client-data.js';
import { isWorkspaceId } from '../services/organizations.js';

export function clientViewGuard(context) {
    const access = captureClientContext(context.store.getState());
    if (!access) return { status: 403 };
    if (context.params.clientId !== undefined && !isWorkspaceId(context.params.clientId)) return { status: 404 };
    return true;
}
export function clientManageGuard(context) {
    return captureClientContext(context.store.getState())?.canManage ? true : { status: 403 };
}
