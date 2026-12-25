// Dev-only Vite HTML entry. Not linked or imported from the production application.
if (import.meta.env.DEV) {
    const { mountShowcase } = await import('./component-showcase.js');
    mountShowcase(document.querySelector('#showcase'));
} else {
    document.querySelector('#showcase').textContent = 'Not found.';
}
