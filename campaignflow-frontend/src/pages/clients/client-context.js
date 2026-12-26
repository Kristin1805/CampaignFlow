import { bindScopedAgencyPage } from '../../workspace/scoped-page.js';
import { captureClientContext, matchesClientContext } from '../../utils/client-data.js';

export function bindClientContext(context, { manage = false } = {}) {
    return bindScopedAgencyPage(context, { capture: captureClientContext, matches: matchesClientContext, manage, feature: 'Client' });
}
