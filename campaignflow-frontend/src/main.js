import './styles/reset.css';
import './styles/variables.css';
import './styles/global.css';
import './styles/typography.css';
import './styles/components.css';
import './styles/ui.css';
import './styles/routing.css';
import './styles/auth.css';
import './styles/app-shell.css';
import { createApp } from './core/app.js';

document.documentElement.classList.add('cf-ui');
export const app = createApp();
void app.start();

if (import.meta.hot) {
    import.meta.hot.dispose(() => app.stop());
}