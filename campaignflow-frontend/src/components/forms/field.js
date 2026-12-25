import { el, uiId } from '../../utils/ui-dom.js';

export function createField({ control, label, hint, error, id = control.id || uiId('cf-field') }) {
    if (!label) throw new TypeError('Fields need a label');
    control.id = id;
    const labelNode = el('label', { className: 'cf-field__label', text: label, attrs: { for: id } });
    if (control.required) labelNode.append(el('span', { text: ' *', attrs: { 'aria-hidden': 'true' } }));
    const hintNode = el('div', { className: 'cf-field__hint', text: hint ?? '', attrs: { id: `${id}-hint`, hidden: !hint } });
    const errorNode = el('div', { className: 'cf-field__error', attrs: { id: `${id}-error`, hidden: true, 'aria-live': 'polite' } });
    const element = el('div', { className: 'cf-field' }, labelNode, control, hintNode, errorNode);
    const setError = (message) => {
        const value = message == null ? '' : String(message);
        errorNode.hidden = !value;
        errorNode.textContent = value;
        control.setAttribute('aria-invalid', String(Boolean(value)));
        const ids = [hint && hintNode.id, value && errorNode.id].filter(Boolean).join(' ');
        if (ids) control.setAttribute('aria-describedby', ids);
        else control.removeAttribute('aria-describedby');
    };
    setError(error);
    return { element, control, setError, setDisabled: disabled => { control.disabled = Boolean(disabled); } };
}
