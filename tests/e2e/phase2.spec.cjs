const { test, expect } = require("./synthetic.cjs");

test.skip(process.env.DTI_PHASE2 !== "1", "Requires phase 2 synthetic server");

test("Save, reload and confirm one recovered draft", async ({
  page,
  request,
}) => {
  const { documents } = await (await request.get("/api/v1/dashboard")).json();
  const id = documents[0].id;
  await page.addInitScript(() => localStorage.setItem("dti-user", "QA-phase2"));
  await page.goto("/#review/" + id + "/IN2/dashboard/");
  const button = (name) => page.getByRole("button", { name, exact: true });
  const reason = page.getByPlaceholder("Lý do duyệt hoặc sửa điểm");
  const text = "Source unavailable for verification";
  await button("Thiếu dữ liệu").click();
  const saved = page.waitForResponse(
    (r) =>
      r.request().method() === "PUT" &&
      r.url().endsWith("/drafts/IN2") &&
      r.request().postDataJSON().content.reason === text,
  );
  await reason.fill(text);
  await button("Lưu nháp").click();
  const row = await (await saved).json();
  expect(row.status).toBe("open");
  await page.reload();
  await expect(reason).toHaveValue(text);
  await expect(button("Thiếu dữ liệu")).toHaveClass(/active/);
  await button("Đối chiếu hoặc bỏ nháp").click();
  await button("Giữ nháp để xem sau").click();
  await expect(reason).toHaveValue(text);
  const confirmed = page.waitForResponse(
    (r) => r.request().method() === "POST" && r.url().endsWith("/reviews"),
  );
  await page.getByRole("button", { name: /^Xác nhận( và tiếp tục)?$/ }).click();
  const response = await confirmed;
  expect(response.request().postDataJSON().refs).toEqual([
    expect.objectContaining({ draft_id: row.draft_id, code: "IN2" }),
  ]);
  const receipt = await response.json();
  expect(receipt.status).toBe("confirmed");
  expect(receipt.events).toHaveLength(1);
  await button("Lịch sử").click();
  await page.getByText(/^Biên nhận của tôi/).click();
  await button("Tra lại biên nhận").click();
  await expect(
    page.getByText("Mã yêu cầu · " + receipt.request_id),
  ).toBeVisible();
});

test("Retry after a lost save detects discard by another session", async ({
  page,
  request,
}) => {
  const { documents } = await (await request.get("/api/v1/dashboard")).json();
  const id = documents[0].id;
  const reviewer = "QA-lost-save";
  const headers = {
    "X-Client-Contract": "dti-2",
    "X-DTI-Reviewer": reviewer,
    "X-DTI-Client": "local",
  };
  const drafts = "/api/v1/assessments/" + id + "/drafts";
  await page.addInitScript(
    (name) => localStorage.setItem("dti-user", name),
    reviewer,
  );
  await page.goto("/#review/" + id + "/IN2/dashboard/");
  const reason = page.getByPlaceholder("Lý do duyệt hoặc sửa điểm");
  const text = "Keep this local edit after the remote discard";
  let original;
  await page.route("**" + drafts + "/IN2", async (route) => {
    if (route.request().method() !== "PUT" || original) return route.continue();
    original = route.request().postDataJSON();
    const committed = await route.fetch();
    expect(committed.ok()).toBeTruthy();
    const { draft_id, draft_version, base_row_version } =
      await committed.json();
    const discarded = await request.post(drafts + "/IN2/resolve", {
      headers,
      data: {
        action: "discard",
        operation_id: "discard-session-two",
        draft_id,
        draft_version,
        base_row_version,
      },
    });
    expect(discarded.ok()).toBeTruthy();
    await route.abort("failed");
  });
  await reason.fill(text);
  await expect(
    page.getByRole("status").filter({ hasText: "Lỗi lưu" }),
  ).toBeVisible();
  expect(original.content.reason).toBe(text);
  const retry = page.waitForRequest(
    (r) => r.method() === "PUT" && r.url().endsWith(drafts + "/IN2"),
  );
  await page.getByRole("button", { name: "Lưu nháp", exact: true }).click();
  expect((await retry).postDataJSON()).toEqual(original);
  await expect(
    page.getByRole("status").filter({ hasText: "Xung đột" }),
  ).toBeVisible();
  await expect(reason).toHaveValue(text);
  expect(
    (await (await request.get(drafts, { headers })).json()).filter(
      (row) => row.code === "IN2",
    ),
  ).toEqual([]);
});

test("Open a report after a retry finishes before the first poll", async ({
  page,
  request,
}) => {
  const { documents } = await (await request.get("/api/v1/dashboard")).json();
  const report = documents[1];
  await page.addInitScript(() =>
    localStorage.setItem("dti-user", "QA-actions"),
  );
  const headers = { "X-Server-Contract": "dti-2" };
  const failed = {
    id: "quick",
    created: new Date().toISOString(),
    source: "test",
    mode: "analyze",
    stage: "finished",
    state: "FAILED",
    detail: "test",
    items: [{ source: "A", state: "FAILED", retry: "analyze" }],
    result: { ids: [], errors: [] },
  };
  let jobs = [failed];
  await page.route("**/api/v1/jobs", (route) =>
    route.fulfill({ headers, json: jobs }),
  );
  await page.route("**/api/v1/jobs/quick/retry?source=A", (route) => {
    jobs = [
      {
        ...failed,
        id: "next",
        state: "SUCCEEDED",
        items: [
          {
            source: "A",
            report_id: report.id,
            run: report.run,
            state: "SUCCEEDED",
          },
        ],
        result: { ids: [report.id], run: report.run, errors: [] },
      },
    ];
    return route.fulfill({ headers, json: { id: "next" } });
  });
  await page.goto("/#jobs");
  await page.getByRole("button", { name: "Phân tích trên CPU" }).click();
  const opened = page.waitForResponse(
    (r) =>
      r.url().includes("/assessments/" + report.id + "?reviewer=") &&
      r.status() === 200,
  );
  await page.getByRole("button", { name: "Mở hồ sơ A" }).click();
  await page.waitForURL("**/#dashboard/" + report.id);
  expect((await (await opened).json()).id).toBe(report.id);
});
