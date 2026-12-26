import { createBrowserPlatform } from './browser-platform.js';
import { createAppView } from './app-view.js';
import { createRouter } from './router.js';
import { createStore } from './store.js';
import { routes } from '../config/routes.js';
import { INITIAL_AUTH_STATE } from '../state/auth-state.js';
import { INITIAL_WORKSPACE_STATE } from '../state/workspace-state.js';
import { createPreferences } from '../storage/preferences.js';
import { authApi } from '../services/auth.js';
import { advanceApiSessionGeneration, subscribeApiUnauthorized } from '../services/api-session-events.js';
import { createAuthController } from '../auth/auth-controller.js';
import { createSessionMonitor } from '../auth/session-monitor.js';
import { authenticationGuard } from '../guards/auth-guard.js';
import { agencyGuard, agencySetupGuard, agencyChooserGuard, agencySettingsGuard } from '../guards/agency-guard.js';
import { clientViewGuard, clientManageGuard } from '../guards/client-guard.js';
import { campaignViewGuard, campaignManageGuard } from '../guards/campaign-guard.js';
import { documentViewGuard } from '../guards/document-guard.js';
import { taskViewGuard, taskManageGuard } from '../guards/task-guard.js';
import { guestGuard } from '../guards/guest-guard.js';
import { clearInvitationToken } from '../workspace/invitation-token.js';
import { workspaceApi } from '../services/workspaces.js';
import { createWorkspaceController, INITIAL_WORKSPACE_DIRECTORY } from '../workspace/workspace-controller.js';

export function createApp({ root = document.querySelector('#app'), routeDefinitions = routes, platform, view, onError, authenticationApi = authApi, workspacesApi = workspaceApi } = {}) {
    const store = createStore({ auth: INITIAL_AUTH_STATE, workspace: INITIAL_WORKSPACE_STATE, workspaceDirectory: INITIAL_WORKSPACE_DIRECTORY });
    const preferences = createPreferences();
    const unsubscribeInvitation = store.subscribe((id, previous) => {
        if (previous && previous !== id) clearInvitationToken();
    }, { selector: state => state.auth.status === 'authenticated' ? state.auth.user.id : null });
    let router, monitor, unsubscribe = null;
    let started = false, disposed = false;
    const auth = createAuthController({
        store, api: authenticationApi, advanceGeneration: advanceApiSessionGeneration,
        onExternalChange: () => { if (started && !disposed) void router.refresh(); },
        onMutationSuccess: () => monitor?.announce()
    });
    const workspace = createWorkspaceController({
        store, api: workspacesApi,
        onContextChange: () => { if (started && !disposed) void router.refresh(); }
    });
    router = createRouter({ routes: routeDefinitions, platform: platform || createBrowserPlatform(), view: view || createAppView(root, { store, preferences, auth, workspace }), store, preferences, auth, workspace, onError });
    router.registerGuard('authentication', authenticationGuard);
    router.registerGuard('guest', guestGuard);
    router.registerGuard('workspace', agencyGuard);
    router.registerGuard('agency-setup', agencySetupGuard);
    router.registerGuard('agency-chooser', agencyChooserGuard);
    router.registerGuard('agency-settings', agencySettingsGuard);
    router.registerGuard('client-view', clientViewGuard);
    router.registerGuard('client-manage', clientManageGuard);
    router.registerGuard('campaign-view', campaignViewGuard);
    router.registerGuard('campaign-manage', campaignManageGuard);
    router.registerGuard('document-view', documentViewGuard);
    router.registerGuard('task-view', taskViewGuard);
    router.registerGuard('task-manage', taskManageGuard);
    monitor = createSessionMonitor({ auth });

    function start() {
        if (disposed) throw new Error('Create a fresh application after stop');
        if (!started) {
            started = true;
            unsubscribe = subscribeApiUnauthorized(() => auth.protectedUnauthorized());
            monitor.start();
            void auth.ensureSession();
        }
        return router.start();
    }

    function stop() {
        if (disposed) return;
        disposed = true;
        started = false;
        monitor.stop();
        unsubscribe?.();
        router.stop();
        auth.dispose();
        workspace.dispose();
        unsubscribeInvitation();
        clearInvitationToken();
        store.reset();
    }

    return Object.freeze({ store, preferences, router, auth, workspace, start, stop });
}
