// Run with: node --test --test-isolation=none tests/test_portal_login.js
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const script = fs.readFileSync(
    process.env.JCNP_LOGIN_SCRIPT || path.join(__dirname, "../jcnp_management/www/jcnp-login/index.js"),
    "utf8"
);

async function login(responses, currentUser = "Guest") {
    const elements = {};
    for (const id of ["jcnp-login-form", "jcnp-email", "jcnp-password", "jcnp-login-button", "jcnp-login-message", "jcnp-show-password"]) {
        elements[id] = { value: "", listeners: {}, focus() {}, addEventListener(event, handler) { this.listeners[event] = handler; } };
    }
    elements["jcnp-email"].value = "student@example.test";
    elements["jcnp-password"].value = "synthetic-password";
    const requests = [];
    const redirects = [];
    const errors = [];
    const context = {
        document: { getElementById: id => elements[id] },
        URLSearchParams,
        console: { error: (...args) => errors.push(args) },
        window: { frappe: {}, location: { replace: route => redirects.push(route) } },
        frappe: { session: { user: currentUser } },
        fetch: async (url, options) => {
            requests.push({ url, options });
            const response = responses[requests.length - 1];
            assert.ok(response, "Unexpected extra network request");
            if (response instanceof Error) throw response;
            return { ok: response.status === undefined || response.status < 400,
                status: response.status || 200, json: async () => response.body };
        }
    };
    context.window.frappe = context.frappe;
    vm.runInNewContext(script, context);
    if (currentUser === "Guest") elements["jcnp-login-form"].listeners.submit({ preventDefault() {} });
    await new Promise(resolve => setImmediate(resolve));
    return { requests, redirects, errors, message: elements["jcnp-login-message"], submit: elements["jcnp-login-button"] };
}

const routes = ["/desk/student-dashboard", "/desk/parent-dashboard", "/desk/navigator-dashboard", "/desk/admin-dashboard"];
for (const route of routes) {
    test(`uses the authenticated home_page without a second request: ${route}`, async () => {
        const result = await login([{ body: { message: "Logged In", home_page: route } }]);
        assert.deepEqual(result.redirects, [route]);
        assert.equal(result.requests.length, 1);
        assert.equal(result.requests[0].options.credentials, "same-origin");
    });
}

test("redirect_to takes precedence over home_page", async () => {
    const result = await login([{ body: { message: "Logged In", redirect_to: routes[0], home_page: "/desk" } }]);
    assert.deepEqual(result.redirects, [routes[0]]);
    assert.equal(result.requests.length, 1);
});

test("a login-page redirect does not hide a valid dashboard home_page", async () => {
    const result = await login([{ body: { message: "Logged In", redirect_to: "/jcnp-login", home_page: routes[0] } }]);
    assert.deepEqual(result.redirects, [routes[0]]);
    assert.equal(result.requests.length, 1);
});

test("missing dashboard route uses the role API with the session cookie", async () => {
    const result = await login([{ body: { message: "No App", home_page: "/" } }, { body: { message: { route: routes[2] } } }]);
    assert.deepEqual(result.redirects, [routes[2]]);
    assert.equal(result.requests[1].url, "/api/method/jcnp_management.api.get_jcnp_user_redirect");
    assert.equal(result.requests[1].options.credentials, "same-origin");
});

test("a login-page route uses the role API instead of looping", async () => {
    const result = await login([{ body: { message: "Logged In", redirect_to: "/jcnp-login" } }, { body: { message: { route: routes[0] } } }]);
    assert.deepEqual(result.redirects, [routes[0]]);
});

test("redirect API failures expose the failed HTTP status and permit retry", async () => {
    const result = await login([{ body: { message: "Logged In" } }, { status: 500, body: {} }]);
    assert.deepEqual(result.redirects, []);
    assert.match(result.message.textContent, /HTTP 500/);
    assert.match(result.message.textContent, /Login successful/);
    assert.equal(result.submit.disabled, false);
});

test("missing portal configuration is shown rather than hidden by the generic error", async () => {
    const result = await login([{ body: { message: "Logged In" } }, { body: { message: { route: "/jcnp-login" } } }]);
    assert.deepEqual(result.redirects, []);
    assert.match(result.message.textContent, /account is not configured/);
});

test("invalid credentials never call the role API or redirect", async () => {
    const result = await login([{ status: 401, body: {} }]);
    assert.deepEqual(result.redirects, []);
    assert.equal(result.requests.length, 1);
    assert.equal(result.message.textContent, "Invalid email address or password.");
});

test("an unfinished two-factor challenge does not redirect or claim success", async () => {
    const result = await login([{ body: { verification: { method: "OTP App" }, tmp_id: "synthetic-challenge" } }]);
    assert.deepEqual(result.redirects, []);
    assert.equal(result.requests.length, 1);
    assert.doesNotMatch(result.message.textContent, /Login successful/);
});

test("Frappe's required password reset retains its native destination", async () => {
    const route = "/update-password?key=synthetic-key";
    const result = await login([{ body: { message: "Password Reset", redirect_to: route } }]);
    assert.deepEqual(result.redirects, [route]);
    assert.equal(result.requests.length, 1);
});

test("a failed role lookup with a generic Desk home does not grant a dashboard", async () => {
    const result = await login([{ body: { message: "Logged In", home_page: "/desk" } }, new Error("Failed to fetch")]);
    assert.deepEqual(result.redirects, []);
    assert.match(result.message.textContent, /Failed to fetch/);
    assert.equal(result.submit.disabled, false);
});

test("an existing authenticated session uses the role API", async () => {
    const result = await login([{ body: { message: { route: routes[1] } } }], "parent@example.test");
    assert.deepEqual(result.redirects, [routes[1]]);
    assert.equal(result.requests.length, 1);
});
