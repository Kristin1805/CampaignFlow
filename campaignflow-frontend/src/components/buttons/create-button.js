import { el, choice } from '../../utils/ui-dom.js';

const states = new WeakMap();

export function createButton({ label = '', variant = 'primary', type = 'button', icon, iconOnly = false, ariaLabel, disabled = false, loading = false, onClick } = {}) {
    if (iconOnly && icon == null) throw new TypeError('Icon buttons need visible icon content');
    if (iconOnly && !ariaLabel && !label) throw new TypeError('Icon buttons need an accessible name');
    if (!iconOnly && !label && !ariaLabel) throw new TypeError('Buttons need an accessible name');
    const button = el('button', { className: `cf-button cf-button--${choice(variant, ['primary', 'secondary', 'outline', 'danger', 'ghost'], 'primary')}${iconOnly ? ' cf-button--icon' : ''}`, attrs: { type: choice(type, ['button', 'submit', 'reset'], 'button'), 'aria-label': ariaLabel || (iconOnly ? label : null) } });
    if (icon != null) button.append(el('span', { className: 'cf-button__icon', attrs: { 'aria-hidden': 'true' } }, icon));
    if (!iconOnly) button.append(el('span', { text: label }));
    const spinner = el('span', { className: 'cf-spinner__ring', attrs: { 'aria-hidden': 'true', hidden: true } });
    button.prepend(spinner);
    states.set(button, { spinner, disabled: Boolean(disabled), loading: false });
    if (onClick) button.addEventListener('click', onClick);
    setButtonLoading(button, loading);
    return button;
}

export function setButtonLoading(button, loading) {
    const state = states.get(button);
    if (!state) throw new TypeError('Expected a CampaignFlow button');
    state.loading = Boolean(loading);
    state.spinner.hidden = !state.loading;
    button.disabled = state.disabled || state.loading;
    button.setAttribute('aria-busy', String(state.loading));
}

export function setButtonDisabled(button, disabled) {
    const state = states.get(button);
    if (!state) throw new TypeError('Expected a CampaignFlow button');
    state.disabled = Boolean(disabled);
    setButtonLoading(button, state.loading);
}
