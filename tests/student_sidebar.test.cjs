const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../jcnp_management/public/js/jcnp_student_sidebar.js'), 'utf8');
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, '../jcnp_management/workspace_sidebar/jcnp_student_portal.json'), 'utf8'));

function harness() {
    const events = {};
    const timers = new Map();
    let nextTimer = 0;
    let route = ['student-dashboard'];
    let links = [];
    let click;
    let confirmations = 0;
    let logoutCalls = 0;
    const document = {};
    const location = { origin: 'https://example.test', hash: '#career-profile', assign(href) { this.assigned = href; }, replace(href) { this.replaced = href; } };
    const wrapper = {
        off() { click = null; return this; },
        on(event, selector, callback) { click = callback; return this; },
        find(selector) {
            const selected = selector.includes('href^') ? links.filter(l => l.url.hash) : links;
            return {
                removeAttr(name) { selected.forEach(l => delete l.attrs[name]); },
                each(callback) { selected.forEach(l => callback.call(l)); }
            };
        }
    };
    const sidebar = {
        sidebar_title: 'JCNP Management', wrapper, setups: 0,
        setup(title) {
            events.sidebar_setup();
            this.sidebar_title = title;
            this.setups++;
            links = fixture.items.filter(i => i.type === 'Link').map(i => {
                const url = new URL(i.url || `/desk/${i.link_to}`, location.origin);
                return { url, href: url.href, hash: url.hash, attrs: { target: '_blank' }, active: false,
                    setAttribute(k, v) { this.attrs[k] = v; }, removeAttribute(k) { delete this.attrs[k]; } };
            });
        }
    };
    const frappe = { get_route: () => route, app: { sidebar }, boot: { workspace_sidebar_item: { 'jcnp student portal': fixture } },
        confirm(message, callback) { confirmations++; callback(); },
        call() { logoutCalls++; return Promise.resolve(); } };
    const $ = element => element === document ? { on(names, fn) { names.split(' ').forEach(n => events[n.split('.')[0]] = fn); } } : {
        parent: () => ({ toggleClass(name, active) { element.active = active; } })
    };
    vm.runInNewContext(source, { frappe, $, document, URL,
        window: { location, addEventListener(name, fn) { events[name] = fn; } },
        setTimeout(fn) { timers.set(++nextTimer, fn); return nextTimer; }, clearTimeout(id) { timers.delete(id); } });
    return { sidebar, frappe, events, location, get links() { return links; },
        setRoute(value) { route = value; },
        flush() { let count = 0; while (timers.size) { assert.ok(++count < 10, 'no sidebar setup loop'); const jobs = [...timers.values()]; timers.clear(); jobs.forEach(fn => fn()); } },
        click(hash, event) { click.call(links.find(l => l.hash === hash), event); },
        get confirmations() { return confirmations; }, get logoutCalls() { return logoutCalls; } };
}

test('restores portal after framework resets and highlights only the selected hash', () => {
    const h = harness();
    h.events['page-change']();
    h.sidebar.setup('JCNP Management');
    h.flush();
    assert.equal(h.sidebar.sidebar_title, 'JCNP Student Portal');
    assert.deepEqual(h.links.filter(l => l.active).map(l => l.hash), ['#career-profile']);
    assert.ok(h.links.filter(l => l.hash).every(l => !l.attrs.target));
    const setups = h.sidebar.setups;
    for (const view of ['home', 'navigator', 'sessions', 'account', 'help', 'unknown', '']) {
        h.location.hash = '#' + view;
        h.events.hashchange(); h.flush();
        assert.deepEqual(h.links.filter(l => l.active).map(l => l.hash), ['#' + (['unknown', ''].includes(view) ? 'home' : view)]);
    }
    assert.equal(h.sidebar.setups, setups);
});

test('assessment pages and cached dashboard return restore the correct sidebar', () => {
    const h = harness();
    for (const page of ['student-mi-assessment', 'student-riasec-assessment', 'student-dashboard']) {
        h.setRoute([page]);
        h.sidebar.setup('JCNP Management');
        h.events['page-change'](); h.events.popstate(); h.flush();
        assert.equal(h.sidebar.sidebar_title, 'JCNP Student Portal');
        assert.equal(h.links.filter(l => l.active).length, 1);
        assert.equal(h.links.find(l => l.active).url.pathname, '/desk/' + page);
    }
});

test('pending work cannot override admin routes or unavailable portal sidebars', () => {
    const h = harness();
    h.events['page-change'](); h.setRoute(['List', 'Student']); h.flush();
    assert.equal(h.sidebar.setups, 0);
    h.setRoute(['student-dashboard']);
    h.frappe.boot.workspace_sidebar_item = {};
    h.events['page-change'](); h.flush();
    assert.equal(h.sidebar.setups, 0);
});

test('hash navigation runs once, preserves modified clicks, and confirms logout', async () => {
    const h = harness(); h.events['page-change'](); h.flush();
    let prevented = 0, stopped = 0;
    const event = { preventDefault() { prevented++; }, stopPropagation() { stopped++; } };
    h.click('#sessions', { ...event, ctrlKey: true });
    assert.equal(prevented, 0);
    h.click('#sessions', event);
    assert.equal(prevented, 1); assert.equal(stopped, 1);
    assert.equal(h.location.assigned, 'https://example.test/desk/student-dashboard#sessions');
    h.click('#logout', event); await Promise.resolve();
    assert.equal(h.confirmations, 1); assert.equal(h.logoutCalls, 1);
    assert.equal(h.location.replaced, '/jcnp-login');
});
