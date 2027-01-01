import api from './api.js';

export const workspaceApi = Object.freeze({
  list: ({ page = 1, page_size = 20 } = {}, options = {}) =>
    api.get('workspaces/', { ...options, query: { page, page_size } }),
  detail: (workspaceId, options = {}) => api.get(workspacePath(workspaceId), options),
});

export function workspacePath(workspaceId) {
  if (typeof workspaceId !== 'string' || !/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(workspaceId)) {
    throw new TypeError('A valid workspace UUID is required.');
  }
  return 'workspaces/' + workspaceId + '/';
}
