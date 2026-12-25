import { el } from '../../utils/ui-dom.js';
import * as ui from '../../components/ui.js';

export function mountShowcase(root) {
    if (!root) throw new TypeError('Showcase root required');
    const row = (...content) => el('div', { className: 'showcase-row' }, content);
    const card = (title, content, wide = false) => { const node = ui.createCard({ title, content }); if (wide) node.classList.add('showcase-wide'); return node; };
    const toasts = ui.createToastRegion();
    const modal = ui.createModal({ title: 'Campaign details', content: el('p', { text: 'This dialog is accessible through keyboard navigation. Press Escape or close it.' }) });
    const confirm = ui.createConfirmDialog({ title: 'Archive campaign?', message: 'This is a demonstration. No data will be changed.', confirmLabel: 'Archive', danger: true });
    const fields = el('div', { className: 'showcase-fields' },
        ui.createInput({ label: 'Campaign name', placeholder: 'Summer campaign', required: true }).element,
        ui.createInput({ label: 'Email', type: 'email', value: 'team@example.com', error: 'Example validation message.' }).element,
        ui.createInput({ label: 'Password', type: 'password', autocomplete: 'new-password' }).element,
        ui.createInput({ label: 'Budget', type: 'number', min: 0, value: '2500' }).element,
        ui.createSelect({ label: 'Status', options: [{ label: 'Draft', value: 'draft' }, { label: 'Active', value: 'active' }], placeholder: 'Choose status' }).element,
        ui.createInput({ label: 'Disabled field', value: 'Read only', disabled: true }).element,
        ui.createInput({ label: 'Description', type: 'textarea', placeholder: 'Campaign details…', hint: 'Plain text.' }).element);
    fields.lastElementChild.classList.add('showcase-full');
    const swatches = el('div', { className: 'showcase-swatches' });
    for (const [label, token] of [['Primary','primary'],['Accent','accent'],['Surface','surface'],['Success','success'],['Warning','warning'],['Danger','danger']]) {
        const sample = el('span'); sample.style.background = `var(--cf-${token})`;
        swatches.append(el('div', { className: 'showcase-swatch' }, sample, el('strong', { text: label }), el('span', { text: `--cf-${token}` })));
    }
    const grid = el('div', { className: 'showcase-grid' });
    grid.append(
        card('Color tokens', swatches),
        card('Buttons & badges', [row(...['primary','secondary','outline','danger','ghost'].map(variant => ui.createButton({ label: variant[0].toUpperCase()+variant.slice(1), variant }))), row(ui.createButton({ label: 'Loading', loading: true }), ui.createButton({ label: 'Disabled', disabled: true }), ui.createButton({ label: 'Add item', iconOnly: true, icon: '+', variant: 'outline', onClick: () => toasts.notify({ message: 'Add action selected.' }) })), row(...['neutral','primary','success','warning','danger','info'].map(tone => ui.createBadge({ label: tone[0].toUpperCase()+tone.slice(1), tone })))]),
        card('Form controls', fields),
        card('Selection & feedback', [ui.createCheckbox({ label: 'Send notifications', checked: true }).element, ui.createSwitch({ label: 'Enable reminders', checked: false }).element, ui.createRadioGroup({ label: 'View mode', options: [{ label: 'List', value: 'list' }, { label: 'Board', value: 'board' }], value: 'list' }).element, ui.createAlert({ title: 'Success', message: 'Changes have been saved.', tone: 'success' }), ui.createAlert({ title: 'Check the form', message: 'Required fields are missing.', tone: 'danger' }), ui.createAlert({ title: 'Reminder', message: 'A deadline is approaching.', tone: 'warning' }), ui.createAlert({ message: 'The current workspace is active.' })]),
        card('Navigation', [ui.createBreadcrumbs({ items: [{ label: 'Home', href: '/' }, { label: 'Components' }] }), ui.createTabs({ label: 'Example tabs', items: [{label:'Overview',content:'Overview panel.'},{label:'Activity',content:'Activity panel.'},{label:'Settings',content:'Settings panel.'}] }).element]),
        card('Overlays', row(ui.createButton({ label: 'Open dialog', onClick: () => modal.open() }), ui.createButton({ label: 'Confirm action', variant: 'outline', onClick: async () => { const result = await confirm.open(); toasts.notify({ message: result ? 'Action confirmed.' : 'Action cancelled.' }); } }), ui.createDropdown({ label: 'Actions', items: [{label:'Duplicate',onSelect:()=>toasts.notify({message:'Duplicate selected.'})},{label:'Archive',onSelect:()=>toasts.notify({message:'Archive selected.'})},{label:'Delete',disabled:true}] }).element, ui.createButton({ label: 'Show toast', variant: 'secondary', onClick: () => toasts.notify({ title: 'Saved', message: 'Demonstration feedback.', tone: 'success' }) }))),
        card('Data table', (() => {
            const rows = [{ name: 'Spring launch', owner: 'Alex', status: 'Active' }, { name: 'Brand refresh', owner: 'Maria', status: 'Draft' }, { name: 'Content calendar', owner: 'Sam', status: 'Completed' }];
            const container = el('div', { className: 'showcase-table' });
            const pager = el('div');
            function renderTable(sort = {key:'name',direction:'asc'}) { const sorted = [...rows].sort((a,b)=>a[sort.key].localeCompare(b[sort.key])*(sort.direction==='asc'?1:-1)); container.replaceChildren(ui.createTable({ caption: 'Example campaigns', rows: sorted, sort, onSort: (key,direction)=>renderTable({key,direction}), columns: [{key:'name',label:'Campaign',sortable:true,rowHeader:true},{key:'owner',label:'Owner',sortable:true},{key:'status',label:'Status',render:r=>ui.createBadge({label:r.status,tone:r.status==='Draft'?'neutral':'success'})}] })); }
            function renderPager(page = 1) { pager.replaceChildren(ui.createPagination({ page, totalPages: 12, onChange: renderPager })); }
            renderTable(); renderPager();
            return [container, pager];
        })(), true),
        card('Loading states', [ui.createSpinner({label:'Loading campaigns…'}), ui.createSkeleton({lines:4})]),
        card('Empty & error states', [ui.createEmptyState({title:'No campaigns yet',message:'New campaigns will appear here.'}), ui.createErrorState({title:'Unable to load records',message:'Please try again.',action:ui.createButton({label:'Retry',variant:'outline',onClick:()=>toasts.notify({message:'Retry selected.'})})})])
    );
    root.replaceChildren(el('header', { className: 'showcase-header' }, el('span', { className: 'showcase-brand', text: 'CampaignFlow' }), el('h1', { text: 'Design system' }), el('p', { text: 'Reusable UI components and their interactive states.' })), grid, modal.element, confirm.element, toasts.element);
    return () => { modal.destroy(); confirm.destroy(); toasts.destroy(); root.replaceChildren(); };
}
