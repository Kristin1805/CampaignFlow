import { NAV_ITEMS } from './navigation.js';

const modules = {
    dashboard: () => import('../pages/dashboard/dashboard-page.js'),
    campaigns: () => import('../pages/campaigns/campaigns-page.js'),
    organizations: () => import('../pages/organizations/workspaces-page.js'),
    tasks: () => import('../pages/tasks/tasks-page.js'),
    calendar: () => import('../pages/calendar/calendar-page.js'),
    clients: () => import('../pages/clients/clients-page.js'),
    documents: () => import('../pages/documents/documents-page.js'),
    approvals: () => import('../pages/approvals/approvals-page.js'),
    optimizer: () => import('../pages/optimizer/optimizer-page.js'),
    analytics: () => import('../pages/analytics/analytics-page.js'),
    notifications: () => import('../pages/notifications/notifications-page.js')
};
export const routes = [
    { name: 'login', path: '/login', title: 'Sign in', meta: { guards: ['guest'] }, load: () => import('../pages/auth/login-page.js') },
    { name: 'register', path: '/register', title: 'Create account', meta: { guards: ['guest'] }, load: () => import('../pages/auth/register-page.js') },
    ...NAV_ITEMS.map(item => ({
        name: item.name, path: item.path, title: item.label,
        meta: { requiresAuth: true },
        load: modules[item.name]
    }))
];
