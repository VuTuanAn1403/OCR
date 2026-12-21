const { test, expect, sourceName, run, python } = require("./synthetic.cjs");
const headers = {
  "X-Client-Contract": "dti-1.5",
  "X-DTI-Reviewer": "QA-REF",
  "X-DTI-Client": "local",
};
test.beforeEach(async ({page}) => {
  await page.addInitScript(() => {
    if (!localStorage.getItem("dti-user")) localStorage.setItem("dti-user", "QA-START");
  });
});
const fs = require("node:fs");
const shot = (name) => test.info().outputPath("mp-" + name + ".png");
const reportLabel = (t) => t + " · Báo cáo thường niên 2020";
async function open(page, company) {
  await page.goto("/");
  await expect(page.locator("#aiModeSelector")).toBeVisible();
  await page.locator("#aiModeSelector").selectOption(run);
  await page
    .locator("#reportSelector")
    .selectOption({ label: reportLabel(company) });
  await expect(page.locator("#metaTicker")).toHaveText(company);
  await page.getByRole("button", { name: "Chọn người duyệt" }).click();
  await page.getByPlaceholder("Ví dụ CG01").fill("QA-MP");
  await page.getByRole("button", { name: "Lưu tên" }).click();
  await expect(page.locator("#metaTicker")).toHaveText(company);
}

test("[tabs] MP · kiểm tra nguồn, duyệt theo nhóm, kiểm định, thực thể và trang gốc", async ({
  page,
}) => {
  const failures = [];
  page.on("pageerror", (e) => failures.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400 && r.url().includes("/api/"))
      failures.push(r.status() + " " + r.url());
  });
  await open(page, "AAA");
  const btn = (name) =>
    page.getByRole("button", { name, exact: typeof name === "string" });
  await expect(page.locator("#indicatorsTableBody .mp-field")).toHaveCount(18);
  await page.locator("#filterStatus").selectOption("positive");
  await expect(page.locator("#indicatorsTableBody tr")).toHaveCount(5);
  await btn("Duyệt nhiều chỉ báo").click();
  const modal = page.getByRole("dialog");
  await expect(
    modal.getByRole("button", { name: "Lưu 0 quyết định" }),
  ).toBeDisabled();
  const codes = ["ST2", "OP2"];
  const reason = (code) => "Chỉ thử trên bản sao " + code;
  const table = page.locator("#indicatorsTableBody");
  // A repeated run shares AAA's decisions. Never overwrite or accept a partial pair.
  const saved = (code) => "QA-MP · " + reason(code);
  if (await table.getByText(saved("ST2"), { exact: true }).count()) {
    for (const code of codes)
      await expect(modal.getByLabel("Chọn " + code, { exact: true })).toHaveCount(0);
    await page.keyboard.press("Escape");
    await expect(modal).toBeHidden();
  } else {
    for (const code of codes) {
      await modal.getByLabel("Chọn " + code, { exact: true }).check();
      await modal.getByLabel("Lý do " + code).fill(reason(code));
    }
    await page.screenshot({ path: shot("batch") });
    await btn("Lưu 2 quyết định").click();
    await expect(page.getByText("Đã lưu 2 quyết định cho AAA")).toBeVisible();
  }
  await page.locator("#filterStatus").selectOption("done");
  // Other tests can review unrelated indicators in the same report.
  for (const code of codes)
    await expect(
      table.locator("tr").filter({ has: page.getByText(code, { exact: true }) })
        .locator("p.rationale-text"),
    ).toHaveText(saved(code));
  await btn(/^2\. Phân tích/).click();
  await expect(
    page.locator("#fieldReliabilityChart .field-rel-item"),
  ).toHaveCount(18);
  await expect(page.locator("#validationTable35Body tr")).toHaveCount(7);
  await expect(page.locator("#perReportValidationTable tbody tr")).toHaveCount(
    10,
  );
  await expect(page.locator("#validationTable35Body")).toContainText(
    "Chưa đánh giá",
  );
  const in2 = page
    .locator(".field-rel-item")
    .filter({ hasText: "IN2 · Trang 24" });
  await in2.getByText("Xem hai nguồn chữ").click();
  await expect(in2.locator(".mp-diff .to").first()).toHaveText(".");
  await in2.locator(".mp-diff").scrollIntoViewIfNeeded();
  await page.screenshot({ path: shot("diff") });
  await in2.getByText("Xem hai nguồn chữ").click();
  await page.getByText(/Tương quan biến – tổng/).click();
  await expect(
    page.locator("#itemTotalCorrelationGrid .corr-chip"),
  ).toHaveCount(18);
  await btn("Đối chiếu PDF cả lượt").click();
  await expect(page.locator("#validationTable35Body")).toContainText(
    "trích dẫn khớp",
    { timeout: 30000 },
  );
  const save = page.waitForEvent("download");
  await btn("Tải kiểm định JSON").click();
  const result = JSON.parse(fs.readFileSync(await (await save).path(), "utf8"));
  expect(result.checks.active).toBe(5);
  expect(result.run_verification.active).toBe(9);
  expect(result.run_verification.checked).toBeGreaterThan(0);
  expect(result.validation.gold).toBe(0);
  expect(result.validation.metrics.mae).toBeNull();
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: shot("checks") });
  await page.locator("#validationTable35").scrollIntoViewIfNeeded();
  await page.screenshot({ path: shot("table35") });
  await btn(/^3\. Kiểm tra/).click();
  await expect(page.locator("#nerChunksTableBody tr")).toHaveCount(20);
  await btn("20 đoạn sau").click();
  await expect(page.locator("#segmentCount")).toContainText("21–40");
  await page.locator("#nerRelevanceFilter").selectOption("candidate");
  await page.getByLabel("Lọc thực thể").selectOption("TECH_SYS");
  await page.getByLabel("Lọc dẫn chứng theo mã").selectOption("IN2");
  await page.locator("#nerSearchInput").fill("he thong ERP");
  await page.getByLabel("Lọc số trang").fill("24");
  const rows = page.locator("#nerChunksTableBody");
  await expect(
    rows.locator("mark.ner-TECH_SYS").filter({ hasText: /ERP/ }).first(),
  ).toContainText(/ERP/);
  await expect(rows.getByText("Trang 24").first()).toBeVisible();
  await page.screenshot({ path: shot("segments") });
  await rows.getByText("Trang 24").first().click();
  await expect(modal.getByAltText("Trang gốc 24")).toBeVisible();
  await expect(modal.locator(".canvas svg rect")).toBeVisible();
  await modal.getByRole("button", { name: "Chữ OCR" }).click();
  await expect(modal.locator(".textrow.picked")).toContainText("ERP");
  await page.keyboard.press("Escape");
  await rows.getByText("ST2", { exact: true }).click();
  await expect(modal.getByAltText("Trang gốc 24")).toBeVisible();
  await page.keyboard.press("Escape");
  await btn("Xóa bộ lọc").click();
  await page
    .locator("#reportSelector")
    .selectOption({ label: reportLabel("BBB") });
  await expect(page.locator(".mp-segments h3")).toContainText("BBB");
  await page.getByLabel("Lọc số trang").fill("48");
  await page.locator("#nerRelevanceFilter").selectOption("noise");
  await page.locator("#nerSearchInput").fill("hop dong thue tai chinh so");
  await expect(rows).toContainText("SYNTH123");
  await page.locator("#nerRelevanceFilter").selectOption("candidate");
  await expect(page.locator("#segmentCount")).toContainText(
    "Không có phân đoạn",
  );
  await page.setViewportSize({ width: 390, height: 844 });
  for (const tab of [/^3\. Kiểm tra/, /^2\. Phân tích/, /^4\. Khung/]) {
    await btn(tab).click();
    await expect(page.locator(".tab-panel.active")).toBeVisible();
    if (tab.source.startsWith("^2"))
      await expect(page.locator("#validationTable35Body")).toBeAttached();
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(390);
  }
  expect(failures).toEqual([]);
});

test("[weights] MP · tập tham chiếu thử, xem trước, chốt và tính lại trên cùng phiên bản", async ({
  page,
  request,
}) => {
  // Guard against writing any fixture to the desktop service.
  const res = await request.get("/api/v1/dashboard");
  expect(new URL(res.url()).port).toBe("8071");
  const d = await res.json();
  const refs = d.documents.filter(
    (r) => r.run === run && ["CCC", "DDD"].includes(r.company),
  );
  expect(refs).toHaveLength(2);
  for (let i = 0; i < 2; i++) {
    const id = refs[i].id;
    const reviews = Object.keys(d.indicators).map((code) => ({
      code,
      score: i,
      reviewer: "QA-REF",
      row_version: 0,
      reason: "Ca thử trọng số trên bản sao",
      coverage_checked: true,
      transcription: i ? { page: 1, text: "Chỉ dùng kiểm thử" } : null,
    }));
    const saved = await request.post(
      "/api/v1/assessments/" + id + "/reviews/batch",
      { headers, data: { reviews } },
    );
    expect(saved.status()).toBe(200);
  }
  await open(page, "CCC");
  const btn = (name) =>
    page.getByRole("button", { name, exact: typeof name === "string" });
  await btn(/^4\. Khung/).click();
  const chart = page.locator("#weightsComparisonChart");
  await expect(chart.locator(".mp-weight")).toHaveCount(54);
  await expect(chart).toContainText("Chia đều");
  await btn("Xem điểm các hồ sơ đủ quyền").click();
  for (const code of ["CCC", "DDD"])
    await page.getByLabel(new RegExp(code + " · 2020 · " + run + "$")).check();
  await page.getByPlaceholder("Mã phiên bản mới").fill("QA_MP_01");
  await expect(btn("Chốt thử nghiệm")).toBeDisabled();
  await btn("Xem trước").click();
  await expect(chart).toContainText("Entropy");
  await expect(btn("Chốt thử nghiệm")).toBeEnabled();
  await btn("Chốt thử nghiệm").click();
  await expect(
    page.getByText("Đã chốt trọng số thử nghiệm QA_MP_01"),
  ).toBeVisible();
  const selector = page.getByLabel("Phiên bản trọng số hiển thị");
  await expect(selector).toHaveValue("QA_MP_01");
  await selector.selectOption("provisional");
  await expect(chart).toContainText("Chia đều");
  await page.evaluate(() => window.scrollTo(0, 0));
  await page.screenshot({ path: shot("weights") });
  await btn(/^2\. Phân tích/).click();
  await page.getByLabel("Cùng phiên bản trọng số").selectOption("QA_MP_01");
  await expect(
    page.locator("#tab-reliability .v31 table tbody tr"),
  ).toHaveCount(2);
  await page.reload();
  await btn(/^4\. Khung/).click();
  await expect(selector).toHaveValue("provisional");
});

test("[preview] MP · dán và đọc tệp Markdown để xem thử CPU, không thêm hồ sơ", async ({
  page,
  request,
}) => {
  await open(page, "AAA");
  const before = await (await request.get("/api/v1/dashboard")).json();
  const click = (name) =>
    page.getByRole("button", { name, exact: true }).click();
  await page.locator("#btnOpenUploadModal").click();
  await click("Văn bản");
  await page.getByLabel("Năm văn bản").fill("2024");
  await page
    .getByLabel("Văn bản báo cáo")
    .fill(
      "Công ty đã duyệt danh mục dự án số, chưa giải ngân, chưa nêu số tiền.",
    );
  await click("Xem thử 18 chỉ báo");
  await expect(page.locator("#previewScores summary")).toHaveCount(18);
  await expect(page.locator("#previewScores")).toContainText("ST2 · 1/3");
  await page.getByLabel("Tệp TXT hoặc Markdown").setInputFiles({
    name: "test.md",
    mimeType: "text/markdown",
    buffer: Buffer.from(
      "--- Trang 5 ---\nCông ty đã đưa hệ thống ERP vào vận hành tại các nhà máy.",
    ),
  });
  await expect(page.getByLabel("Văn bản báo cáo")).toHaveValue(/ERP/);
  await click("Xem thử 18 chỉ báo");
  await expect(page.locator("#previewScores")).toContainText("IN2 · 2/3");
  const file = page.waitForEvent("download");
  await click("Tải JSON xem thử");
  const preview = JSON.parse(
    fs.readFileSync(await (await file).path(), "utf8"),
  );
  expect(preview.verified).toBe(false);
  expect(preview.scores.IN2.evidence[0].page).toBe(5);
  const after = await (await request.get("/api/v1/dashboard")).json();
  expect(after.documents.length).toBe(before.documents.length);
  expect(after.runs.length).toBe(before.runs.length);
});

test("[blind] MP · tạo hai gói độc lập, nhập phiếu, phân xử và mở lại trên báo cáo tổng hợp", async ({
  page,
  request,
}) => {
  const list = await request.get("/api/v1/sources", {headers});
  expect(new URL(list.url()).port).toBe("8071");
  const batches = (await list.json()).filter((x) => x.kind === "analysis");
  const source = batches.find((x) => x.name === sourceName);
  expect(source).toBeDefined();
  const job = await (
    await request.post("/api/v1/jobs", {
      headers,
      data: {
        mode: "analyze",
        source: source.id,
        company_name: "Đơn vị thử MP",
        industry: "CN",
        industry_source: "Mẫu thử trang 1",
      },
    })
  ).json();
  async function readJob() {
    return (await request.get("/api/v1/jobs/" + job.id, {headers})).json();
  }
  await expect
    .poll(async () => (await readJob()).state, { timeout: 30000 })
    .toBe("SUCCEEDED");
  const batch = (await readJob()).result;
  await page.goto("/");
  await page.locator("#aiModeSelector").selectOption(batch.run);
  await expect(page.locator("#metaCompanyName")).toHaveText("Đơn vị thử MP");
  await expect(page.locator("#metaIndustry")).toHaveText("CN");
  await page.getByRole("button", { name: "Chọn người duyệt" }).click();
  await page.getByPlaceholder("Ví dụ CG01").fill("QA-BLIND");
  await page.getByRole("button", { name: "Lưu tên" }).click();
  await page.getByRole("button", { name: /^2\. Phân tích/ }).click();
  const file = (values) => ({
    name: "submissions.json",
    mimeType: "application/json",
    buffer: Buffer.from(JSON.stringify(values)),
  });
  let values;
  for (let n = 1; n <= 2; n++) {
    await page.getByPlaceholder("Mã chuyên gia").fill("RATER-" + n);
    const waiting = page.waitForEvent("download");
    await page.getByRole("button", { name: "Tạo gói độc lập" }).click();
    const zipPath = await (await waiting).path();
    const html = require("node:child_process").execFileSync(
      python,
      [
        "-B",
        "-X",
        "utf8",
        "-c",
        "import sys,zipfile;sys.stdout.buffer.write(zipfile.ZipFile(sys.argv[1]).read('index.html'))",
        zipPath,
      ],
      { encoding: "utf8", windowsHide: true },
    );
    const fixture = JSON.parse(
      html.split("<script>const data=")[1].split(", el=id=>")[0],
    );
    expect(fixture.scores).toBeUndefined();
    expect(fixture.weights).toBeUndefined();
    values = Object.fromEntries(
      Object.keys(fixture.indicators).map((k) => [
        k,
        {
          page: 1,
          quote: k === "IN2" ? "hệ thống ERP" : "",
          reason: "Thử phân xử cục bộ",
          score: k === "IN2" ? n : 0,
        },
      ]),
    );
    const { sha, rater, rubric } = fixture;
    await page
      .getByLabel("Nhập phiếu đã chấm")
      .setInputFiles(
        file({ values, package: fixture.package, sha, rater, rubric }),
      );
    await expect(page.getByText("Đã nộp " + n + "/2 phiếu")).toBeVisible();
  }
  const completed = page.waitForEvent("download");
  await page.getByLabel("Nhập kết quả phân xử").setInputFiles(file(values));
  const saved = JSON.parse(
    fs.readFileSync(await (await completed).path(), "utf8"),
  );
  expect(saved.inter.n).toBe(18);
  expect(saved.machine.n).toBe(18);
  await expect(page.locator("#validationTable35Body")).toContainText(
    "18 cặp hợp lệ",
  );
  await page.reload();
  await expect(page.getByText("Đã phân xử · QA-BLIND")).toBeVisible();
  await expect(
    page.getByRole("button", { name: "Tải lại kết quả phân xử" }),
  ).toBeVisible();
  await expect(
    page.locator("#perReportValidationTable tbody tr"),
  ).toContainText("0/18");
});
