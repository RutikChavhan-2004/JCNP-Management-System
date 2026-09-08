const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../jcnp_management/public/js/jcnp_student_sidebar.js'), 'utf8');
const fixture = JSON.parse(fs.readFileSync(path.join(__dirname, '../jcnp_management/workspace_sidebar/jcnp_student_portal.json'), 'utf8'));

const fixtures = Object.fromEntries(['student', 'admin', 'parent', 'navigator'].map(role => {
    const data = JSON.parse(fs.readFileSync(path.join(__dirname, `../jcnp_management/workspace_sidebar/jcnp_${role}_portal.json`), 'utf8'));
    return [data.title.toLowerCase(), data];
}));

function harness(storage = new Map()) {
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
            links = (fixtures[title.toLowerCase()] || fixture).items.filter(i => i.type === 'Link').map(i => {
                const url = new URL(i.url || `/desk/${i.link_to.toLowerCase().replace(/ /g, "-")}`, location.origin);
                return { url, href: url.href, hash: url.hash, attrs: { target: '_blank' }, active: false,
                    setAttribute(k, v) { this.attrs[k] = v; }, removeAttribute(k) { delete this.attrs[k]; } };
            });
        }
    };
    const frappe = { get_route: () => route, app: { sidebar }, boot: { workspace_sidebar_item: { ...fixtures } },
        confirm(message, callback) { confirmations++; callback(); },
        call(options) { logoutCalls++; const result = this.logoutError ? { exc: 'failed' } : {}; options?.callback?.(result); return Promise.resolve(result); } };
    frappe.app.redirect_to_login = function () { location.replace('/login'); };
    // Match Desk's logout lifecycle, including the server-error guard.
    frappe.app.logout = function () {
        this.logged_out = true;
        return frappe.call({ method: 'logout', callback: result => {
            if (!result.exc) this.redirect_to_login();
        } });
    };
    const $ = element => element === document ? { on(names, fn) { names.split(' ').forEach(n => events[n.split('.')[0]] = fn); } } : {
        parent: () => ({ toggleClass(name, active) { element.active = active; } })
    };
    vm.runInNewContext(source, { frappe, $, document, URL,
        window: { sessionStorage: { getItem: key => storage.get(key), setItem: (key, value) => storage.set(key, value), removeItem: key => storage.delete(key) }, location, addEventListener(name, fn) { events[name] = fn; } },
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

test('hash navigation runs once and preserves modified clicks', async () => {
    const h = harness(); h.events['page-change'](); h.flush();
    let prevented = 0, stopped = 0;
    const event = { preventDefault() { prevented++; }, stopPropagation() { stopped++; } };
    h.click('#sessions', { ...event, ctrlKey: true });
    assert.equal(prevented, 0);
    h.click('#sessions', event);
    assert.equal(prevented, 1); assert.equal(stopped, 1);
    assert.equal(h.location.assigned, 'https://example.test/desk/student-dashboard#sessions');
});

for (const role of ['student', 'admin', 'parent', 'navigator']) {
    test(`${role}: every sidebar link survives a framework reset and back/forward`, () => {
        const h = harness();
        const data = fixtures[`jcnp ${role} portal`];
        h.setRoute([`${role}-dashboard`]);
        for (const item of data.items.filter(item => item.url && !item.url.endsWith('#logout'))) {
            h.location.hash = new URL(item.url, h.location.origin).hash;
            h.sidebar.setup('JCNP Management');
            h.events['page-change'](); h.events.hashchange(); h.events.popstate(); h.flush();
            assert.equal(h.sidebar.sidebar_title, data.title);
            assert.deepEqual(h.links.filter(link => link.active).map(link => link.hash), [h.location.hash]);
        }
    });
    test(`${role}: header logout remains available after removing sidebar logout`, async () => {
        {
            const h = harness(); h.setRoute([`${role}-dashboard`]);
            h.events['page-change'](); h.flush();
            assert.ok(h.links.every(link => link.hash !== '#logout'));
            await h.frappe.app.logout();
            assert.equal(h.logoutCalls, 1);
            assert.equal(h.location.replaced, '/jcnp-login');
            assert.equal(h.frappe.app.logged_out, true);
        }
    });
}

test('logout failure does not redirect; normal Desk logout keeps its original destination', async () => {
    const h = harness(); h.events['page-change'](); h.flush();
    h.frappe.logoutError = true;
    await h.frappe.app.logout();
    assert.equal(h.location.replaced, undefined);
    h.frappe.logoutError = false;
    h.setRoute(['List', 'Unrelated DocType']);
    await h.frappe.app.logout();
    assert.equal(h.location.replaced, '/login');
});

test('only admin has native user and permission links; existing dashboard links keep their order', () => {
    const admin = fixtures['jcnp admin portal'];
    assert.deepEqual(admin.items.filter(item => item.url).map(item => item.url.split('#')[1]), [
        'home', 'students', 'parents', 'navigators', 'assessments', 'reports',
        'assignments', 'sessions', 'consent', 'analytics', 'settings'
    ]);
    assert.deepEqual(admin.items.filter(item => item.link_to).map(item => [item.link_type, item.link_to]), [
        ['DocType', 'Interest Registration'], ['DocType', 'User'], ['DocType', 'User Permission'], ['Page', 'permission-manager']
    ]);
    for (const role of ['student', 'parent', 'navigator']) {
        assert.ok(fixtures[`jcnp ${role} portal`].items.every(item => !['User', 'User Permission', 'permission-manager'].includes(item.link_to)));
    }
});

test('admin record navigation preserves sidebar through forms, lists, and refresh', () => {
    const h = harness(); h.setRoute(['admin-dashboard']);
    h.events['page-change'](); h.flush();
    for (const [doctype, hash] of [['Student', '#students'], ['Parent Profile', '#parents'], ['Navigator Profile', '#navigators'], ['MI Assessment', '#assessments'], ['Career Report', '#reports'], ['Navigation Session', '#sessions'], ['JCNP Assignment', '#assignments']]) {
        for (const route of [['Form', doctype, 'TEST-001'], ['List', doctype]]) {
            h.setRoute(route); h.sidebar.setup('JCNP Management');
            h.events['page-change'](); h.events['form-refresh'](); h.flush();
            assert.equal(h.sidebar.sidebar_title, 'JCNP Admin Portal');
            assert.deepEqual(h.links.filter(l => l.active).map(l => l.hash), [hash]);
        }
    }
    h.setRoute(['Form', 'User', 'test@example.test']); h.events['page-change'](); h.flush();
    assert.equal(h.sidebar.sidebar_title, 'JCNP Admin Portal');
    assert.equal(h.links.find(l => l.active).url.pathname, '/desk/user');
});

test('changing portals replaces record context and unrelated pages release it', () => {
    const h = harness();
    for (const [role, type, view] of [['parent', 'Student', '#children'], ['navigator', 'Student', '#students']]) {
        h.setRoute([`${role}-dashboard`]); h.events['page-change'](); h.flush();
        const title = h.sidebar.sidebar_title;
        h.setRoute(['Form', type, 'TEST-001']); h.sidebar.setup('JCNP Management');
        h.events['page-change'](); h.flush();
        assert.equal(h.sidebar.sidebar_title, title);
        assert.deepEqual(h.links.filter(l => l.active).map(l => l.hash), [view]);
    }
    h.setRoute(['Workspaces', 'Other']); h.sidebar.setup('Other'); h.events['page-change'](); h.flush();
    assert.equal(h.sidebar.sidebar_title, 'Other');
    h.setRoute(['List', 'Student']); h.events['page-change'](); h.flush();
    assert.equal(h.sidebar.sidebar_title, 'Other');
});

test('portal context survives a full-page record navigation in the same tab', () => {
    const storage = new Map();
    const dashboard = harness(storage);
    dashboard.setRoute(['admin-dashboard']); dashboard.events['page-change'](); dashboard.flush();
    const reloaded = harness(storage);
    reloaded.setRoute(['Form', 'Student', 'TEST-001']); reloaded.flush();
    assert.equal(reloaded.sidebar.sidebar_title, 'JCNP Admin Portal');
    assert.deepEqual(reloaded.links.filter(l => l.active).map(l => l.hash), ['#students']);
});
