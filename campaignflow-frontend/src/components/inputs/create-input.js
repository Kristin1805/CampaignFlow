import { el, choice } from '../../utils/ui-dom.js';
import { createField } from '../forms/field.js';

export function createInput({ id, name, label, type = 'text', value = '', placeholder, hint, error, required = false, disabled = false, autocomplete, min, max, step, maxLength, rows = 4, onInput } = {}) {
    const textarea = type === 'textarea';
    const control = el(textarea ? 'textarea' : 'input', { className: 'cf-input', attrs: {
        id, name, placeholder, required, disabled, autocomplete,
        type: textarea ? null : choice(type, ['text', 'email', 'password', 'number', 'search', 'tel', 'url', 'date', 'datetime-local'], 'text'),
        rows: textarea ? rows : null, min, max, step, maxlength: maxLength
    } });
    control.value = value ?? '';
    if (onInput) control.addEventListener('input', event => onInput(control.value, event));
    return createField({ control, id, label, hint, error });
}
