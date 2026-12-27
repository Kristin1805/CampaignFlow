import './styles/reset.css';
import './styles/variables.css';
import './styles/global.css';
import './styles/typography.css';
import './styles/components.css';
import './styles/ui.css';
import './styles/routing.css';
import './styles/auth.css';
import './styles/app-shell.css';
import './styles/organizations.css';
import './styles/agency.css';
import './styles/clients.css';
import './styles/campaigns.css';
import './styles/tasks.css';
import './styles/task-attachments.css';
import './styles/documents.css';
import './styles/document-editor.css';
import { scrubInvitationLocation } from './workspace/invitation-token.js';
import { createApp } from './core/app.js';

// Scrub the email token before auth redirects; production should also set Referrer-Policy on index.html.
scrubInvitationLocation(window.location, window.history);
let referrer = document.querySelector('meta[name="referrer"]');
if (!referrer) { referrer=document.createElement('meta'); referrer.name='referrer'; document.head.prepend(referrer); }
referrer.content='no-referrer';
document.documentElement.classList.add('cf-ui');
export const app = createApp();
void app.start();

if (import.meta.hot) {
    import.meta.hot.dispose(() => app.stop());
}