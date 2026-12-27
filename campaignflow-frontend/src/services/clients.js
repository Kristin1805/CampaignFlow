import api from './api.js';
import { requireId } from './organizations.js';
import { CLIENT_PAGE_SIZE, CLIENT_NAME_LIMIT, clientPayload, checkedClient, checkedClientPage } from '../utils/client-data.js';

const collection = workspaceId => 'workspaces/' + requireId(workspaceId) + '/clients/';
const detail = (workspaceId, clientId) => collection(workspaceId) + requireId(clientId) + '/';

export function createClientApi(client = api) {
    return Object.freeze({
        async list(workspaceId, { page = 1, search = '', includeArchived = false } = {}, options = {}) {
            if (!Number.isSafeInteger(page) || page < 1 || typeof search !== 'string' || [...search].length > CLIENT_NAME_LIMIT || typeof includeArchived !== 'boolean') throw new TypeError('Invalid client filters');
            const raw = await client.get(collection(workspaceId), { ...options, query: { page, page_size: CLIENT_PAGE_SIZE, search: search.trim() || undefined, include_archived: includeArchived } });
            return checkedClientPage(raw, workspaceId, { page, includeArchived });
        },
        async detail(workspaceId, clientId, options = {}) {
            return checkedClient(await client.get(detail(workspaceId, clientId), options), workspaceId, clientId);
        },
        async create(workspaceId, values, options = {}) {
            const result = checkedClient(await client.post(collection(workspaceId), clientPayload(values), options), workspaceId);
            if (result.is_archived) throw new TypeError('Unexpected archived client');
            return result;
        },
        async update(workspaceId, clientId, values, options = {}) {
            const result = checkedClient(await client.patch(detail(workspaceId, clientId), clientPayload(values), options), workspaceId, clientId);
            if (result.is_archived) throw new TypeError('Unexpected archived client');
            return result;
        },
        async archive(workspaceId, clientId, options = {}) {
            const result = await client.delete(detail(workspaceId, clientId), options);
            if (result !== null) throw new TypeError('Unexpected archive response');
        },
        async restore(workspaceId, clientId, options = {}) {
            const result = checkedClient(await client.post(detail(workspaceId, clientId) + 'restore/', undefined, options), workspaceId, clientId);
            if (result.is_archived) throw new TypeError('Client restoration was not confirmed');
            return result;
        }
    });
}
export const clientApi = createClientApi();
