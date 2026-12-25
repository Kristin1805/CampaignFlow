import { el, choice } from '../../utils/ui-dom.js';

export function createBadge({ label, tone = 'neutral' } = {}) {
    return el('span', { className: `cf-badge cf-badge--${choice(tone, ['neutral', 'primary', 'success', 'warning', 'danger', 'info'], 'neutral')}`, text: label });
}
