const { test, expect, sourceName, run } = require("./synthetic.cjs");
const path = require("node:path");
const fs = require("node:fs");
const tmp = (p) => test.info().outputPath(p);
test("[diagram] Sơ đồ kiến trúc V3.1 dùng cú pháp Mermaid hợp lệ", async ({
  page,
}) => {
  const md = fs.readFileSync(
    path.join(__dirname, "../../docs/THIET_KE_HE_THONG_V3_1.md"),
    "utf8",
  );
  const graph = md
    .replaceAll("\r\n", "\n")
    .split("\x60\x60\x60mermaid\n")[1]
    .split("\x60\x60\x60")[0];
  await page.setContent('<main id="demo"></main>');
  await page.addScriptTag({
    path: path.join(
      __dirname,
      "../../frontend/node_modules/mermaid/dist/mermaid.min.js",
    ),
  });
  const result = await page.evaluate(async (text) => {
    mermaid.initialize({ startOnLoad: false });
    const { svg } = await mermaid.render("chart", text);
    document.querySelector("main").innerHTML = svg;
    return svg.includes("backend/data");
  }, graph);
  expect(result).toBeTruthy();
  await page.screenshot({ path: tmp("architecture.png"), fullPage: true });
});
test("[F2] Liên kết duyệt và lịch sử thiếu hoặc sai ID không được mở hồ sơ thay thế", async ({
  baseURL,
  page,
  request,
}) => {
  const missing = "khong-ton-tai";
  const { documents } = await (await request.get("/api/v1/dashboard")).json();
  expect(documents.some((d) => d.id === missing)).toBe(false);
  const control = documents.find((d) => d.run === run && d.company === "BBB");
  const replacement = documents.find(
    (d) => d.run === run && d.company === "AAA",
  );
  expect(control.id).not.toBe(replacement.id);
  const reviewer = "QA-F2";
  await page.addInitScript(
    (name) => localStorage.setItem("dti-user", name),
    reviewer,
  );
  const errors = [];
  const posts = [];
  const assessments = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("request", (r) => {
    if (r.method() === "POST") posts.push(r.url());
    // Count attempts, including aborted requests and nested verification calls.
    const url = new URL(r.url());
    if (
      r.method() === "GET" &&
      /^\/api\/v1\/assessments(\/|$)/.test(url.pathname)
    )
      assessments.push(url.pathname + url.search);
  });
  page.on("response", (r) => {
    if (!new URL(r.url()).pathname.startsWith("/api/")) return;
    if (r.status() >= 400) errors.push(r.status() + " " + r.url());
  });
  const dialog = page.getByRole("dialog");
  const alert = page.getByRole("alert");
  const back = page.getByRole("button", { name: "Về tổng quan", exact: true });
  const selected = () =>
    page.evaluate(() => localStorage.getItem("mp-document"));
  async function exposure() {
    const response = await request.get("/__gd0__/exposure", {
      params: { reviewer },
      maxRedirects: 0,
    });
    expect(response.status()).toBe(200);
    return (await response.json()).companies;
  }

  // A valid direct link must prevail over the dashboard default.
  expect(await exposure()).toEqual([]);
  await page.goto("/#review/" + control.id + "/IN2/dashboard/");
  await expect(dialog.locator(".overviewbar h2")).toHaveText("BBB · 2020");
  await expect(dialog.locator(".codes button.active b")).toHaveText("IN2");
  expect(await selected()).toBe(control.id);
  const details = assessments.filter((url) =>
    /^\/api\/v1\/assessments\/[^/?]+(\?|$)/.test(url),
  );
  expect(details).toEqual([
    "/api/v1/assessments/" + control.id + "?reviewer=" + reviewer,
  ]);
  expect(await exposure()).toEqual(["BBB"]);

  async function expectBlocked(hash) {
    await expect(alert).toBeVisible();
    await expect(alert).toContainText("Không thể mở hồ sơ");
    await expect(back).toBeVisible();
    await expect(dialog).toHaveCount(0);
    await expect(page.locator("#metaTicker")).toHaveCount(0);
    expect(page.url()).toBe(baseURL + "/" + hash);
    expect(await selected()).toBe(control.id);
    expect(await exposure()).toEqual(["BBB"]);
    expect(assessments).toEqual([]);
  }

  for (const section of ["review", "history"]) {
    const tail = section === "review" ? "/IN2/dashboard/" : "//dashboard/";
    for (const suffix of ["/" + missing + tail, "", "/" + tail]) {
      const hash = "#" + section + suffix;
      await test.step(hash, async () => {
        // Let verification for the valid report finish before changing the hash.
        await expect(page.getByText("Đang đọc dữ liệu…")).toHaveCount(0);
        assessments.length = 0;
        await page.evaluate((value) => {
          location.hash = value;
        }, hash);
        await expectBlocked(hash);
        await page.reload();
        await expectBlocked(hash);
        if (hash === "#review/" + missing + tail)
          await page.screenshot({ path: tmp("F2.png") });

        await back.click();
        await expect(page).toHaveURL("/#dashboard");
        await expect(alert).toHaveCount(0);
        await expect(dialog).toHaveCount(0);
        await expect(page.locator("#metaTicker")).toHaveText("BBB");
        await expect(page.locator("#reportSelector")).toHaveValue(control.id);
        expect(await selected()).toBe(control.id);
      });
    }
  }
  expect(await exposure()).toEqual(["BBB"]);
  expect(posts).toEqual([]);
  expect(errors).toEqual([]);
});

test("[dashboard] MP Transformation · 4 tab, 18 nhãn, trang gốc, quyết định và tệp xuất", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (e) => {
    errors.push(e.message);
    console.error(e.message);
  });
  await page.addInitScript(() => { if (!localStorage.getItem("dti-user")) localStorage.setItem("dti-user", "QA-CHART"); });
  await page.goto("/");
  const button = (name) =>
    page.getByRole("button", { name, exact: typeof name === "string" });
  await expect(page.locator("h1.app-title")).toHaveText(
    "AI BÁO CÁO CHUYỂN ĐỔI",
  );
  await expect(page.locator(".brand-badge")).toHaveText("MP TRANSFORMATION");
  await expect(page.locator("nav.tabs-nav .tab-btn")).toHaveCount(4);
  await expect(page.locator("#indicatorsTableBody tr")).toHaveCount(18);
  await expect(page.locator("#pillarChartContainer .pillar-track")).toHaveCount(
    6,
  );
  await expect(
    page.locator("#industryComparisonContainer .pillar-track"),
  ).toHaveCount(1);
  await expect(page.locator("aside")).toHaveCount(0);
  await page
    .locator("#reportSelector")
    .selectOption({ label: "BBB · Báo cáo thường niên 2020" });
  await expect(page.locator("#metaTicker")).toHaveText("BBB");
  await expect(page.locator("#kpiFaithfulnessRate")).toHaveText("8");
  await page
    .locator("#reportSelector")
    .selectOption({ label: "AAA · Báo cáo thường niên 2020" });
  await expect(page.locator("#metaTicker")).toHaveText("AAA");
  await page.reload();
  await expect(page.locator("#metaTicker")).toHaveText("AAA");
  await page.screenshot({ path: tmp("mp-dashboard.png") });
  await page.locator("#filterPillar").selectOption("IN");
  await expect(page.locator("#indicatorsTableBody tr")).toHaveCount(3);
  await page.locator("#filterPillar").selectOption("ALL");
  await button("Chọn người duyệt").click();
  await page.getByPlaceholder("Ví dụ CG01").fill("TEST-LOCAL-1");
  await button("Lưu tên").click();
  await button("Trang 24 · IN2").click();
  await expect(page.getByAltText(/Trang gốc 24/)).toBeVisible({
    timeout: 12000,
  });
  const rect = page.locator(".canvas svg rect");
  await expect(rect).toBeVisible();
  const mark = await rect.boundingBox(),
    img = await page.locator(".canvas img").boundingBox();
  expect(mark.width).toBeGreaterThan(30);
  expect(mark.x).toBeGreaterThanOrEqual(img.x);
  expect(mark.x + mark.width).toBeLessThanOrEqual(img.x + img.width + 1);
  await page.screenshot({ path: tmp("mp-review.png") });
  await page.locator(".ev summary").first().click();
  await expect
    .poll(() =>
      page
        .getByAltText("Ảnh cắt dẫn chứng")
        .first()
        .evaluate((x) => x.naturalWidth),
    )
    .toBeGreaterThan(0);
  await page.locator(".ev summary").first().click();
  await page.getByText("Chép bổ sung từ trang PDF").click();
  await button("Dùng trang đang xem").click();
  const area = page.locator(".mp-mark");
  await area.scrollIntoViewIfNeeded();
  await expect
    .poll(() => area.locator("img").evaluate((img) => img.naturalWidth))
    .toBeGreaterThan(0);
  await area.scrollIntoViewIfNeeded();
  const pos = await area.boundingBox();
  await page.mouse.move(pos.x + 12, pos.y + 30);
  await page.mouse.down();
  await page.mouse.move(pos.x + 120, pos.y + 70, { steps: 5 });
  await page.mouse.up();
  await expect(area.locator("span")).toBeVisible();
  await page.getByPlaceholder("Nguyên văn đọc từ ảnh PDF").fill("ERP");
  const write = page.waitForRequest(
    (req) => req.method() === "POST" && req.url().endsWith("/reviews"),
  );
  await page
    .getByPlaceholder("Lý do duyệt hoặc sửa điểm")
    .fill("Thử giao diện trên bản sao");
  await button("Xác nhận và tiếp tục").click();
  await expect(page.getByText("Đã lưu quyết định IN2")).toBeVisible();
  const manual = (await write).postDataJSON().transcription;
  expect(manual.page).toBe(24);
  expect(manual.text).toBe("ERP");
  expect(manual.region).toHaveLength(4);
  expect(manual.region.every((n) => n >= 0 && n <= 1)).toBeTruthy();
  await page.reload();
  await button("Lịch sử").click();
  await expect(
    page.getByRole("dialog").getByText("Thử giao diện trên bản sao"),
  ).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.locator("#kpiVerifiedCount")).toHaveText("1");
  await button(/^2\. Phân tích/).click();
  await expect(page.getByText("Chấm độc lập và phân xử")).toBeVisible();
  await expect(page.getByText("So sánh điểm đã duyệt")).toBeVisible();
  await button(/^3\. Kiểm tra/).click();
  await expect(page.getByText("Bộ đếm 86 từ khóa")).toBeVisible();
  await button(/^4\. Khung/).click();
  await expect(page.locator("#rubricTableBody tr")).toHaveCount(18);
  await expect(page.getByText("Tập tham chiếu đã duyệt")).toBeVisible();
  await button(/^1\. Tổng quan/).click();
  for (const [name, suffix] of [
    ["Tải PDF Báo cáo", "pdf"],
    ["JSON 18 Nhãn", "json"],
    ["CSV Báo cáo", "csv"],
    ["Excel", "xlsx"],
  ]) {
    const download = page.waitForEvent("download", { timeout: 14000 });
    await button(name).click();
    const f = await download;
    expect(f.suggestedFilename().endsWith("." + suffix)).toBeTruthy();
    expect(await f.failure()).toBeNull();
    if (suffix === "json")
      expect(
        Object.keys(JSON.parse(fs.readFileSync(await f.path(), "utf8")).scores),
      ).toHaveLength(18);
  }
  await button("Bản xuất và lịch sử").click();
  await expect(page.getByText("Hiện hành", { exact: true })).toBeVisible();
  await page.keyboard.press("Escape");
  await page.setViewportSize({ width: 390, height: 844 });
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: tmp("mp-mobile.png") });
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.setViewportSize({ width: 1440, height: 945 });
  await page.locator("#btnOpenUploadModal").click();
  const sources = page.getByLabel("Thư mục kết quả đã đăng ký");
  await expect(sources).toBeVisible();
  await button("Nhận dạng PDF mới").click();
  await expect(page.getByRole("dialog").getByRole("checkbox")).toBeChecked();
  await button("Dùng kết quả OCR").click();
  await sources.selectOption({ label: sourceName });
  await button("Bắt đầu phân tích").click();
  await button("Mở báo cáo").first().click({ timeout: 20000 });
  await expect(page.locator("#metaTicker")).toHaveText("TEST");
  const firstRun = await page.locator("#aiModeSelector").inputValue();
  const firstId = await page.locator("#reportSelector").inputValue();
  await button("Phân tích lại").click();
  await expect(button("Mở báo cáo")).toHaveCount(2, { timeout: 20000 });
  await button("Mở báo cáo").first().click();
  // The ticker is identical. Wait for the second assessment to load.
  await expect(page.locator("#aiModeSelector")).not.toHaveValue(firstRun);
  await expect(page.locator("#reportSelector")).not.toHaveValue(firstId);
  await expect(page.locator("#metaTicker")).toHaveText("TEST");
  expect(errors).toEqual([]);
});
