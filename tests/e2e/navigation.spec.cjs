const { test: base, expect, run } = require("./synthetic.cjs");

const review = (doc) => "#review/" + doc.id + "/IN2/dashboard/";
const selected = (page) =>
  page.evaluate(() => localStorage.getItem("mp-document"));

const test = base.extend({
  navigation: async ({ page, request, baseURL }, use) => {
    await page.addInitScript(() => { if (!localStorage.getItem("dti-user")) localStorage.setItem("dti-user", "QA-START"); });
    const dashboard = await request.get("/api/v1/dashboard", {
      maxRedirects: 0,
    });
    expect(dashboard.status()).toBe(200);
    const { documents } = await dashboard.json();
    const find = (company) =>
      documents.find((d) => d.run === run && d.company === company);
    const a = find("AAA");
    const b = find("BBB");
    expect(a.id).not.toBe(b.id);

    // Hold each browser request independently, including repeated IDs.
    const pending = [];
    const detail = /^\/api\/v1\/assessments\/([^/]+)$/;
    await page.route(
      (url) => url.origin === baseURL && detail.test(url.pathname),
      (route) => {
        pending.push(route);
      },
    );
    async function next(expected) {
      await expect.poll(() => pending.length).toBe(1);
      const route = pending.shift();
      const req = route.request();
      expect(req.method()).toBe("GET");
      const id = detail.exec(new URL(req.url()).pathname)[1];
      const doc = expected ?? documents.find((d) => d.id === id);
      expect(id).toBe(doc.id);
      const response = await route.fetch({ maxRedirects: 0 });
      expect(response.status()).toBe(200);
      const report = await response.json();
      expect(report).toMatchObject({ id, run: doc.run });
      async function reply(overrides = {}, { closedSession = false } = {}) {
        // A closed client rejects after headers, before consuming the response body.
        // Require delivery of the old response, but not a complete body read in that case.
        const finished = closedSession
          ? page.waitForResponse((r) => r.request() === req && r.status() === 200)
          : page.waitForEvent("requestfinished", (r) => r === req);
        // Keep the actual server contract so the UI reaches its id/run checks.
        await route.fulfill({ response, json: { ...report, ...overrides } });
        await finished;
        // Give React a render opportunity before asserting that nothing changed.
        await page.evaluate(
          () =>
            new Promise((done) =>
              requestAnimationFrame(() => requestAnimationFrame(done)),
            ),
        );
      }
      return {
        doc,
        reply,
        reviewer: new URL(req.url()).searchParams.get("reviewer"),
      };
    }
    await use({ a, b, next, pending });
    expect(pending).toHaveLength(0);
  },
});

async function expectClosed(page, cached) {
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.locator("#metaTicker")).toHaveCount(0);
  expect(await selected(page)).toBe(cached);
}

async function expectBlocked(page, cached) {
  const alert = page.getByRole("alert");
  await expect(alert).toBeVisible();
  await expect(alert).toContainText("Không thể mở hồ sơ");
  await expectClosed(page, cached);
}

async function expectReview(page, doc) {
  await expect(page.getByRole("dialog").locator(".overviewbar h2")).toHaveText(
    doc.company + " · " + doc.year,
  );
  await expect(page.locator("#metaTicker")).toHaveText(doc.company);
  await expect(page.locator("#reportSelector")).toHaveValue(doc.id);
  await expect(page.getByRole("alert")).toHaveCount(0);
  expect(await selected(page)).toBe(doc.id);
}

test("[navigation] mở danh sách từ liên kết lỗi chỉ tải hồ sơ người dùng chọn", async ({
  page,
  navigation: { a, b, next, pending },
}) => {
  await page.addInitScript(
    (id) => localStorage.setItem("mp-document", id),
    a.id,
  );
  await page.goto("/#review/not-present/IN2/dashboard/");
  await expectBlocked(page, a.id);
  await page.getByRole("button", { name: /^Danh sách/ }).click();
  const open = page.getByRole("button", { name: "Mở BBB", exact: true });
  await expect(open).toBeVisible();
  expect(pending).toHaveLength(0);
  await open.click();
  await (await next(b)).reply();
  await expect(page.locator("#metaTicker")).toHaveText("BBB");
  expect(await selected(page)).toBe(b.id);
});

test("[navigation] bị từ chối truy cập thì giữ lựa chọn cũ và không thử ID khác", async ({
  page,
  navigation: { a, b, pending },
}) => {
  await page.addInitScript(
    (id) => localStorage.setItem("mp-document", id),
    b.id,
  );
  await page.goto("/" + review(a));
  await expect.poll(() => pending.length).toBe(1);
  const route = pending.shift();
  expect(new URL(route.request().url()).pathname).toBe(
    "/api/v1/assessments/" + a.id,
  );
  await route.fulfill({
    status: 403,
    json: { detail: "Không được phép truy cập" },
  });
  await expectBlocked(page, b.id);
  await expect(page.getByRole("alert")).toContainText(
    "Không được phép truy cập",
  );
  expect(new URL(page.url()).hash).toBe(review(a));
});

test("[navigation] đổi người duyệt trong lúc tải thì bỏ phản hồi của phiên cũ", async ({
  page,
  navigation: { a, next },
}) => {
  await page.goto("/" + review(a));
  const old = await next(a);
  expect(old.reviewer).toBe("QA-START");
  await page.getByRole("button", { name: "Chọn người duyệt" }).click();
  await page.getByPlaceholder("Ví dụ CG01").fill("QA-F2-NEW");
  await page.getByRole("button", { name: "Lưu tên" }).click();
  const latest = await next(a);
  expect(latest.reviewer).toBe("QA-F2-NEW");
  await old.reply({ company_name: "Phiên cũ" }, { closedSession: true });
  await expectClosed(page, null);
  await latest.reply({ company_name: "Phiên mới" });
  await expectReview(page, a);
  await expect(page.locator("#metaCompanyName")).toHaveText("Phiên mới");
});

test("[navigation] đường dẫn hợp lệ ở lượt khác ưu tiên hơn lựa chọn đã lưu", async ({
  page,
  navigation: { a, b, next },
}) => {
  await page.addInitScript(
    (id) => localStorage.setItem("mp-document", id),
    a.id,
  );
  const other = "synthetic_other_run";
  await page.route("**/api/v1/dashboard", async (route) => {
    const response = await route.fetch({ maxRedirects: 0 });
    const data = await response.json();
    data.documents.find((d) => d.id === b.id).run = other;
    data.runs.push({ ...data.runs.find((r) => r.id === run), id: other });
    await route.fulfill({ response, json: data });
  });
  await page.goto("/" + review(b));
  const request = await next(b);
  await expectClosed(page, a.id);
  await request.reply({ run: other });
  await expectReview(page, b);
  await expect(page.locator("#aiModeSelector")).toHaveValue(other);
});

test("[navigation] A → B → A chỉ áp dụng phản hồi của lần mở A cuối cùng", async ({
  page,
  navigation: { a, b, next },
}) => {
  await page.goto("/" + review(a));
  const first = await next(a);
  await expectClosed(page, null);
  await page.goto("/" + review(b));
  const second = await next(b);
  await expectClosed(page, null);
  await page.goto("/" + review(a));
  const latest = await next(a);
  await expectClosed(page, null);

  await latest.reply({ company_name: "AAA mới" });
  await expectReview(page, a);
  await second.reply();
  await expectReview(page, a);
  await first.reply({ company_name: "AAA cũ" });
  await expectReview(page, a);
  await expect(page.locator("#metaCompanyName")).toHaveText("AAA mới");
});

test("[navigation] phản hồi đến sau liên kết lịch sử sai không mở lại hồ sơ", async ({
  page,
  navigation: { a, b, next },
}) => {
  await page.goto("/" + review(a));
  await (await next(a)).reply();
  await expectReview(page, a);
  await page.goto("/" + review(b));
  const late = await next(b);
  await expectClosed(page, a.id);
  const hash = "#history/unknown-history-id//dashboard/";
  await page.goto("/" + hash);
  await expectBlocked(page, a.id);
  await late.reply();
  await expectBlocked(page, a.id);
  expect(new URL(page.url()).hash).toBe(hash);
});

for (const field of ["id", "run"]) {
  test(`[navigation] từ chối phản hồi chứa ${field} sai`, async ({
    page,
    navigation: { a, b, next },
  }) => {
    await page.addInitScript(
      (id) => localStorage.setItem("mp-document", id),
      b.id,
    );
    await page.goto("/" + review(a));
    const detail = await next(a);
    await expectClosed(page, b.id);
    await detail.reply({ [field]: field === "id" ? b.id : run + "_other" });
    await expectBlocked(page, b.id);
    expect(new URL(page.url()).hash).toBe(review(a));
  });
}

test("[navigation] lựa chọn cũ không tự mở hồ sơ khác trước khi người dùng về tổng quan", async ({
  page,
  navigation: { next, pending },
}) => {
  const stale = "expired-document";
  await page.addInitScript(
    (id) => localStorage.setItem("mp-document", id),
    stale,
  );
  await page.goto("/");
  await expectBlocked(page, stale);
  expect(pending).toHaveLength(0);
  await page.getByRole("button", { name: "Về tổng quan", exact: true }).click();
  const { doc, reply } = await next();
  await reply();
  await expect(page.locator("#metaTicker")).toHaveText(doc.company);
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);
  expect(await selected(page)).toBe(doc.id);
});
