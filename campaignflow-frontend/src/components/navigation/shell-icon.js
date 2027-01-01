import { el } from '../../utils/ui-dom.js';

// Small dependency-free typographic icons. The visible label is always the accessible name.
const GLYPHS = Object.freeze({ dashboard: '▦', campaigns: '◉', tasks: '☑', calendar: '▤', workspaces: '▥', clients: '♙', documents: '▧', approvals: '✓', optimizer: '✳', analytics: '▥', notifications: '♢', menu: '☰', collapse: '‹', expand: '›', chevron: '⌄', close: '×', logout: '↪', arrow: '→' });
export function shellIcon(name) {
    return el('span', { className: 'cf-shell-icon cf-shell-icon--' + name, text: GLYPHS[name] || '•', attrs: { 'aria-hidden': 'true' } });
}
