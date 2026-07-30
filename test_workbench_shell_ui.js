const assert = require('assert');
const fs = require('fs');

const html = fs.readFileSync('web/index.html', 'utf8');
const css = fs.readFileSync('web/app.css', 'utf8');

assert.strictEqual((css.match(/^:root\s*\{/gm) || []).length, 1, 'design tokens must have one source');
for (const token of [
  '--canvas', '--chrome', '--surface', '--surface-raised', '--line',
  '--text-primary', '--text-secondary', '--accent', '--success',
  '--pending', '--pending-surface', '--danger', '--info',
]) assert.match(css, new RegExp(`${token}\\s*:`));

assert.match(html, /id="uploadDisclosure"/);
assert.match(html, /<meta name="theme-color" content="#171917">/);
assert.match(html, /class="skip-link" href="#mainContent"/);
assert.match(html, /id="mainContent"/);
assert.match(html, /id="taskStatusBar"[^>]*aria-label="当前任务状态"/);
assert.match(html, /id="pendingPageTask"[^>]*aria-pressed="false"/);
assert.match(html, /class="mobile-task-nav"[^>]*aria-label="移动工作区导航"/);
assert.match(css, /url\("\/static\/assets\/bronze-texture-background\.webp"\)/);
assert.match(css, /\.topbar::before/);
assert.match(css, /\.sidebar::before/);
assert.doesNotMatch(css, /body[^\{]*\{[^\}]*bronze-texture-background/s);
assert.match(css, /@media \(max-width:\s*719px\)/);
assert.match(css, /min-height:\s*44px/);
assert.match(css, /touch-action:\s*manipulation/);
assert.match(css, /font-variant-numeric:\s*tabular-nums/);

console.log('workbench shell UI contracts passed');
