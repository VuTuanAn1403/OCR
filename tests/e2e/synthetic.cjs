const {
  test: base,
  expect,
} = require("../../frontend/node_modules/@playwright/test");
const path = require("node:path");

const run = "gd0_synthetic";
const sourceName = "synthetic01";
const python = path.resolve(
  __dirname,
  "../../backend/.venv",
  process.platform === "win32" ? "Scripts/python.exe" : "bin/python",
);
const test = base.extend({
  // Even a detail GET records reviewer exposure. Check the fixture before
  // opening the app or exercising any API other than the test-only marker.
  synthetic: [
    async ({ baseURL, request, context }, use) => {
      expect(baseURL).toBe("http://127.0.0.1:8071");
      const res = await request.get("/__gd0__", { maxRedirects: 0 });
      expect(res.status()).toBe(200);
      expect(await res.json()).toMatchObject({ fixture: "synthetic-v1" });
      const blocked = [];
      await context.route(/^https?:/, (route) => {
        const origin = new URL(route.request().url()).origin;
        if (origin === baseURL) return route.continue();
        blocked.push(origin);
        return route.abort();
      });
      await use(true);
      expect(blocked).toEqual([]);
    },
    { auto: true },
  ],
});

module.exports = { test, expect, run, sourceName, python };
