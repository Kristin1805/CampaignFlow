// Route names and labels are shared by the router, sidebar and module landing pages.
const group = (label, items) => Object.freeze({ label, items: Object.freeze(items.map(Object.freeze)) });

export const NAVIGATION = Object.freeze([
    group('Agency', [
        { name: 'dashboard', path: '/', label: 'Dashboard', icon: 'dashboard' },
        { name: 'campaigns', path: '/campaigns', label: 'Campaigns', icon: 'campaigns' },
        { name: 'tasks', path: '/tasks', label: 'Tasks', icon: 'tasks', description: 'Organize work, deadlines and assignments.' },
        { name: 'calendar', path: '/calendar', label: 'Calendar', icon: 'calendar', description: 'Plan campaign timelines and milestones.' }
    ]),
    group('Manage', [
        { name: 'organizations', path: '/organizations', label: 'Agency settings', icon: 'workspaces' },
        { name: 'clients', path: '/clients', label: 'Clients', icon: 'clients', description: 'Manage client relationships.' },
        { name: 'documents', path: '/documents', label: 'Documents', icon: 'documents', description: 'Organize campaign documents.' },
        { name: 'approvals', path: '/approvals', label: 'Approvals', icon: 'approvals', description: 'Review and approve campaign work.' }
    ]),
    group('Insights', [
        { name: 'optimizer', path: '/optimizer', label: 'Optimizer', icon: 'optimizer', description: 'Plan resource allocation.' },
        { name: 'analytics', path: '/analytics', label: 'Analytics', icon: 'analytics', description: 'Explore campaign performance.' },
        { name: 'notifications', path: '/notifications', label: 'Notifications', icon: 'notifications', description: 'Review updates and reminders.' }
    ])
]);
export const NAV_ITEMS = Object.freeze(NAVIGATION.flatMap(group => group.items));
export function navigationItem(name) { return NAV_ITEMS.find(item => item.name === name); }
export function activeNavigation(route) {
    // Detail routes can opt into a parent link by setting meta.navigation.
    return navigationItem(route?.meta?.navigation || route?.name) || null;
}
