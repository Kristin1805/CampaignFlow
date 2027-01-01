import { el } from '../../utils/ui-dom.js';
import { createField } from '../forms/field.js';

export function createSelect({ id, name, label, options = [], value, placeholder, required = false, disabled = false, hint, error, onChange } = {}) {
    const control = el('select', { className: 'cf-input cf-select', attrs: { id, name, required, disabled } });
    if (placeholder != null) control.append(el('option', { text: placeholder, attrs: { value: '', disabled: true } }));
    for (const option of options) {
        control.append(el('option', { text: option.label, attrs: { value: String(option.value), disabled: option.disabled } }));
    }
    if (value != null) control.value = String(value);
    else if (placeholder != null) control.value = '';
    if (onChange) control.addEventListener('change', event => onChange(control.value, event));
    return createField({ control, id, label, hint, error });
}
