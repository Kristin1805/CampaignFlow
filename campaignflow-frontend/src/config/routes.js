import { legacyPage } from '../core/legacy-page.js';

async function loadLegacy(importPage, exportName) {
    const [page, sidebar] = await Promise.all([importPage(), import('../components/navigation/sidebar.js')]);
    return legacyPage(page[exportName], sidebar.renderSidebar);
}

export const routes = [
    { name: 'login', path: '/login', title: 'Sign in', meta: { guards: ['guest'] }, load: () => import('../pages/auth/login-page.js') },
    { name: 'register', path: '/register', title: 'Create account', meta: { guards: ['guest'] }, load: () => import('../pages/auth/register-page.js') },
    { name: 'dashboard', path: '/', title: 'Dashboard', meta: { requiresAuth: true }, load: () => loadLegacy(() => import('../pages/dashboard/dashboard-page.js'), 'renderDashboardPage') },
    { name: 'campaigns', path: '/campaigns', title: 'Campaigns', meta: { requiresAuth: true }, load: () => loadLegacy(() => import('../pages/campaigns/campaigns-page.js'), 'renderCampaignsPage') }
];
