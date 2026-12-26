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
    { name:'agency-setup',path:'/agency/setup',title:'Set up your agency',meta:{requiresAuth:true,layout:'onboarding',guards:['agency-setup']},load:()=>import('../pages/organizations/new-workspace-page.js') },
    { name:'agency-select',path:'/agency/select',title:'Choose your agency',meta:{requiresAuth:true,layout:'onboarding',guards:['agency-chooser']},load:()=>import('../pages/agency/select-agency-page.js') },
    { name:'workspace-new',path:'/organizations/new',title:'Set up your agency',meta:{requiresAuth:true,layout:'onboarding',guards:['agency-setup']},load:()=>import('../pages/organizations/new-workspace-page.js') },
    { name:'workspace-detail',path:'/organizations/:workspaceId',title:'Agency details',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'organizations'},load:()=>import('../pages/organizations/workspace-detail-page.js') },
    { name:'invitation-accept',path:'/invitations/accept',title:'Accept invitation',meta:{requiresAuth:true,layout:'onboarding'},load:()=>import('../pages/organizations/accept-invitation-page.js') },
    { name:'invitation-intake',path:'/invitations/:token',title:'Invitation',meta:{},load:()=>import('../pages/organizations/invitation-intake-page.js') },
    { name:'document-new',path:'/documents/new',title:'New document',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'documents',guards:['document-view']},load:()=>import('../pages/documents/new-document-page.js') },
    { name:'document-detail',path:'/documents/:documentId',title:'Document details',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'documents',guards:['document-view']},load:()=>import('../pages/documents/document-detail-page.js') },
    { name:'document-editor',path:'/documents/:documentId/editor',title:'Document editor',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'documents',guards:['document-view']},load:()=>import('../pages/documents/document-editor-page.js') },
    { name:'campaign-tasks',path:'/campaigns/:campaignId/tasks',title:'Campaign tasks',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'tasks',guards:['task-view']},load:()=>import('../pages/tasks/campaign-tasks-page.js') },
    { name:'task-new',path:'/campaigns/:campaignId/tasks/new',title:'New task',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'tasks',guards:['task-view','task-manage']},load:()=>import('../pages/tasks/new-task-page.js') },
    { name:'task-detail',path:'/campaigns/:campaignId/tasks/:taskId',title:'Task details',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'tasks',guards:['task-view']},load:()=>import('../pages/tasks/task-detail-page.js') },
    { name:'task-edit',path:'/campaigns/:campaignId/tasks/:taskId/edit',title:'Edit task',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'tasks',guards:['task-view','task-manage']},load:()=>import('../pages/tasks/edit-task-page.js') },
    { name:'campaign-new',path:'/campaigns/new',title:'New campaign',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'campaigns',guards:['campaign-view','campaign-manage']},load:()=>import('../pages/campaigns/new-campaign-page.js') },
    { name:'campaign-detail',path:'/campaigns/:campaignId',title:'Campaign details',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'campaigns',guards:['campaign-view']},load:()=>import('../pages/campaigns/campaign-detail-page.js') },
    { name:'campaign-edit',path:'/campaigns/:campaignId/edit',title:'Edit campaign',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'campaigns',guards:['campaign-view','campaign-manage']},load:()=>import('../pages/campaigns/edit-campaign-page.js') },
    { name:'client-new',path:'/clients/new',title:'New client',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'clients',guards:['client-view','client-manage']},load:()=>import('../pages/clients/new-client-page.js') },
    { name:'client-detail',path:'/clients/:clientId',title:'Client details',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'clients',guards:['client-view']},load:()=>import('../pages/clients/client-detail-page.js') },
    { name:'client-edit',path:'/clients/:clientId/edit',title:'Edit client',meta:{requiresAuth:true,requiresWorkspace:true,navigation:'clients',guards:['client-view','client-manage']},load:()=>import('../pages/clients/edit-client-page.js') },
    ...NAV_ITEMS.map(item => ({
        name: item.name, path: item.path, title: item.label,
        meta: { requiresAuth: true, requiresWorkspace: true, ...(item.name === 'organizations' ? { guards: ['agency-settings'] } : item.name === 'clients' ? { guards: ['client-view'] } : item.name === 'campaigns' ? { guards: ['campaign-view'] } : item.name === 'tasks' ? { guards: ['task-view'] } : item.name === 'documents' ? { guards: ['document-view'] } : {}) },
        load: modules[item.name]
    }))
];
