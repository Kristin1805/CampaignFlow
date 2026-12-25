import { el, uiId } from '../../utils/ui-dom.js';

export function createCheckbox({ id = uiId('cf-check'), name, label, checked = false, disabled = false, required = false, value = 'on', switchStyle = false, onChange } = {}) {
    if (!label) throw new TypeError('Checkboxes need a label');
    const control = el('input', { className: switchStyle ? 'cf-switch__control' : 'cf-check__control', attrs: { id, name, type: 'checkbox', value, disabled, required, role: switchStyle ? 'switch' : null } });
    control.checked = checked;
    const element = el('label', { className: switchStyle ? 'cf-switch' : 'cf-check', attrs: { for: id } }, control, el('span', { text: label }));
    if (onChange) control.addEventListener('change', event => onChange(control.checked, event));
    return { element, control, setDisabled: value => { control.disabled = Boolean(value); } };
}

export function createSwitch(options) {
    return createCheckbox({ ...options, switchStyle: true });
}

export function createRadioGroup({ name = uiId('cf-radio'), label, options = [], value, required = false, disabled = false, onChange } = {}) {
    if (!label) throw new TypeError('Radio groups need a label');
    const element = el('fieldset', { className: 'cf-radio-group', attrs: { disabled } }, el('legend', { className: 'cf-field__label', text: label }));
    const controls = options.map(option => {
        const id = uiId('cf-radio');
        const control = el('input', { className: 'cf-check__control', attrs: { id, type: 'radio', name, value: String(option.value), required, disabled: option.disabled } });
        control.checked = value != null && String(value) === control.value;
        if (onChange) control.addEventListener('change', event => { if (control.checked) onChange(control.value, event); });
        element.append(el('label', { className: 'cf-check', attrs: { for: id } }, control, el('span', { text: option.label })));
        return control;
    });
    return { element, controls, getValue: () => controls.find(control => control.checked)?.value ?? null, setDisabled: value => { element.disabled = Boolean(value); } };
}
