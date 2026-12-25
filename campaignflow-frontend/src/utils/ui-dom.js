let nextId = 0;

export function uiId(prefix = 'cf') {
    return `${prefix}-${++nextId}`;
}

export function appendContent(parent, content) {
    for (const item of Array.isArray(content) ? content : [content]) {
        if (item == null || item === false) continue;
        if (Array.isArray(item)) appendContent(parent, item);
        else if (item instanceof Node) parent.append(item);
        else parent.append(document.createTextNode(String(item)));
    }
    return parent;
}

export function el(tag, { className, text, attrs = {} } = {}, ...children) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    for (const [name, value] of Object.entries(attrs)) {
        if (value == null || value === false) continue;
        if (/^on/i.test(name) || name.toLowerCase() === 'srcdoc') throw new TypeError('Unsafe attribute');
        node.setAttribute(name, value === true ? '' : String(value));
    }
    if (text != null) node.textContent = String(text);
    return appendContent(node, children);
}

export function choice(value, options, fallback) {
    return options.includes(value) ? value : fallback;
}

export function internalHref(value) {
    if (typeof value !== 'string' || !value.startsWith('/') || value.startsWith('//') || /[\\\u0000-\u0020\u007f]/.test(value)) throw new TypeError('Expected an internal path');
    const url = new URL(value, location.origin);
    if (url.origin !== location.origin || url.pathname.startsWith('//')) throw new TypeError('External URL not allowed');
    return url.pathname + url.search + url.hash;
}
