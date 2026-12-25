import { el } from '../../utils/ui-dom.js';
import { clientFilterQuery, readClientFilters } from '../../utils/client-data.js';

export function clientLink(context, name, clientId, filters = readClientFilters(context.query)) {
    return context.link(name, { params: clientId ? { clientId } : {}, query: clientFilterQuery(filters) });
}
export function clientAction(label, href, variant = 'outline') {
    return el('a', { className: 'cf-button cf-button--' + variant, text: label, attrs: { href } });
}
