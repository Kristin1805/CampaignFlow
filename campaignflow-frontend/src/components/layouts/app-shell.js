import { createPageScope } from '../../core/page-lifecycle.js';
import { createBreadcrumbs } from '../ui.js';
import { el } from '../../utils/ui-dom.js';
import { createAppSidebar } from '../navigation/app-sidebar.js';
import { createWorkspacePicker } from '../navigation/workspace-picker.js';
import { createProfileMenu } from '../navigation/profile-menu.js';
import { activeNavigation } from '../../config/navigation.js';
import { shellIcon } from '../navigation/shell-icon.js';

export function createAppShell({ store, preferences, auth, workspace, navigate }) {
    const scope = createPageScope();
    const userId = store.getState().auth.user.id;
    const sidebar = createAppSidebar();
    const sidebarSlot = el('div', { className: 'cf-shell-sidebar-slot' }, sidebar.element);
    const menuButton = el('button', { className: 'cf-shell-icon-button cf-shell-menu-button', attrs: { type: 'button', 'aria-label': 'Open navigation', 'aria-controls': 'cf-mobile-navigation', 'aria-expanded': 'false' } }, shellIcon('menu'));
    const collapseButton = el('button', { className: 'cf-shell-icon-button cf-shell-collapse-button', attrs: { type: 'button', 'aria-controls': 'cf-app-sidebar' } });
    const crumb = el('div', { className: 'cf-shell-crumb' });
    const picker = createWorkspacePicker({ store, workspace, scope });
    const profile = createProfileMenu({ store, auth, navigate, scope });
    const header = el('header', { className: 'cf-shell-header' },
        el('div', { className: 'cf-shell-header__leading' }, menuButton, collapseButton, crumb),
        el('div', { className: 'cf-shell-header__actions' }, picker.element, profile.element));
    const content = el('div', { className: 'cf-shell-content', attrs: { id: 'cf-shell-content' } });
    const skip = el('a', { className: 'cf-shell-skip', text: 'Skip to content', attrs: { href: '#cf-shell-content' } });
    const closeButton = el('button', { className: 'cf-shell-icon-button cf-shell-drawer__close', attrs: { type: 'button', 'aria-label': 'Close navigation' } }, shellIcon('close'));
    const drawer = el('dialog', { className: 'cf-shell-drawer', attrs: { id: 'cf-mobile-navigation', 'aria-label': 'Navigation' } }, closeButton);
    const element = el('div', { className: 'cf-app-shell' }, skip, sidebarSlot, el('div', { className: 'cf-shell-main' }, header, content), drawer);

    const mobile = window.matchMedia('(max-width: 860px)');
    function closeDrawer(restoreFocus = false) {
        if (!drawer.open) return;
        drawer.close();
        menuButton.setAttribute('aria-expanded', 'false');
        if (restoreFocus && menuButton.isConnected && mobile.matches) menuButton.focus();
    }
    function syncBreakpoint() {
        closeDrawer();
        if (mobile.matches) drawer.append(sidebar.element);
        else sidebarSlot.append(sidebar.element);
    }
    scope.listen(mobile, 'change', syncBreakpoint);
    syncBreakpoint();
    scope.listen(menuButton, 'click', () => {
        if (!mobile.matches || drawer.open) return;
        closePopovers();
        drawer.showModal();
        menuButton.setAttribute('aria-expanded', 'true');
        closeButton.focus();
    });
    scope.listen(closeButton, 'click', () => closeDrawer(true));
    scope.listen(drawer, 'cancel', event => { event.preventDefault(); closeDrawer(true); });
    scope.listen(drawer, 'click', event => { if (event.target === drawer) closeDrawer(true); });
    scope.listen(drawer, 'close', () => menuButton.setAttribute('aria-expanded', 'false'));
    // Keep modified link clicks native; ordinary clicks close the mobile drawer.
    scope.listen(sidebar.element, 'click', event => {
        if (event.target.closest('a[href]') && event.button === 0 && !event.ctrlKey && !event.metaKey && !event.altKey && !event.shiftKey) closeDrawer(true);
    });
    function applyCollapse(value) {
        element.classList.toggle('is-collapsed', value);
        collapseButton.replaceChildren(shellIcon(value ? 'expand' : 'collapse'));
        collapseButton.setAttribute('aria-label', value ? 'Expand sidebar' : 'Collapse sidebar');
        collapseButton.setAttribute('aria-expanded', String(!value));
        collapseButton.title = value ? 'Expand sidebar' : 'Collapse sidebar';
    }
    applyCollapse(preferences.get().sidebarCollapsed);
    scope.listen(collapseButton, 'click', () => applyCollapse(preferences.update({ sidebarCollapsed: !preferences.get().sidebarCollapsed }).sidebarCollapsed));

    const popovers = [profile];
    function closePopovers() { for (const popover of [profile]) popover.close(); }
    for (const popover of popovers) {
        scope.listen(popover.element, 'toggle', () => {
            if (popover.element.open) for (const other of popovers) { if (other !== popover) other.close(); }
        });
        scope.listen(popover.element, 'keydown', event => {
            if (event.key === 'Escape' && popover.element.open) { event.preventDefault(); popover.close({ focus: true }); }
        });
        scope.listen(popover.element, 'focusout', event => {
            // Moving focus outside via keyboard should dismiss the nonmodal popover.
            if (event.relatedTarget && !popover.element.contains(event.relatedTarget) && popover.element.open) popover.close();
        });
    }
    scope.listen(document, 'pointerdown', event => {
        for (const popover of popovers) if (!popover.element.contains(event.target)) popover.close();
    });
    scope.listen(skip, 'click', event => {
        event.preventDefault();
        const target = content.querySelector('main') || content;
        target.tabIndex = -1;
        target.focus();
    });
    function update(route) {
        const item = activeNavigation(route);
        sidebar.update(route);
        const title = item?.label || (typeof route?.title === 'string' ? route.title : 'CampaignFlow');
        const items = route?.name === 'dashboard' ? [{ label: 'Dashboard' }] :
            route?.meta?.navigation && item ? [{label:'Dashboard',href:'/'},{label:item.label,href:item.path},{label:route.title || title}] :
            [{ label: 'Dashboard', href: '/' }, { label: title }];
        crumb.replaceChildren(createBreadcrumbs({ items }));
    }
    function setContent(node, route) {
        if (route) update(route);
        content.replaceChildren(node);
        closeDrawer();
        closePopovers();
    }
    function dispose() { closeDrawer(); scope.dispose(); element.remove(); }
    return Object.freeze({ element, userId, setContent, dispose });
}
