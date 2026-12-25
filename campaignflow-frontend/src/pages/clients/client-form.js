import { el } from '../../utils/ui-dom.js';
import { createAlert, createButton, createInput, setButtonLoading, setButtonDisabled } from '../../components/ui.js';
import { CLIENT_NAME_LIMIT, clientError, clientPayload } from '../../utils/client-data.js';

export function createClientForm({ access, initial = {}, submitLabel, cancel, onSubmit }) {
    const { scope } = access;
    const name = createInput({ label: 'Client name', name: 'name', required: true, maxLength: CLIENT_NAME_LIMIT * 2, value: initial.name || '', placeholder: 'e.g. Studio North' });
    const description = createInput({ label: 'Description', name: 'description', type: 'textarea', rows: 6, value: initial.description || '', placeholder: 'Add notes about this client' });
    const feedback = el('div', { attrs: { 'aria-live': 'polite' } });
    const submit = createButton({ label: submitLabel, type: 'submit' });
    const form = el('form', { className: 'cf-client-form', attrs: { novalidate: true } }, feedback, name.element, description.element,
        el('div', { className: 'cf-page-actions' }, submit, cancel));
    let busy = false, uncertain = false;
    function lock(value) {
        busy = value; name.setDisabled(value || uncertain); description.setDisabled(value || uncertain);
        setButtonDisabled(submit, uncertain); setButtonLoading(submit, value);
    }
    scope.listen(form, 'submit', async event => {
        event.preventDefault();
        if (!access.active() || busy || uncertain) return;
        feedback.replaceChildren(); name.setError(null); description.setError(null);
        const raw = { name: name.control.value, description: description.control.value };
        if (!raw.name.trim() || [...raw.name.trim()].length > CLIENT_NAME_LIMIT) { name.setError('Enter a client name of 1–255 characters.'); name.control.focus(); return; }
        lock(true);
        try { await onSubmit(clientPayload(raw)); }
        catch (error) {
            if (!access.active()) return;
            const info = clientError(error, { mutation: true });
            // Never resend an ambiguous POST or PATCH automatically. Navigate away and verify first.
            uncertain = info.uncertain || error?.status === 403 || error?.status === 404;
            name.setError(info.fields.name); description.setError(info.fields.description);
            feedback.replaceChildren(createAlert({ tone: 'danger', message: info.message }),
                uncertain && el('p', { className: 'cf-muted', text: 'Return to the client list or details and check the current state before making another change.' }));
        } finally { if (access.active()) lock(false); }
    });
    return form;
}
