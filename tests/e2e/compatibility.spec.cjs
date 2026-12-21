const { test, expect } = require("./synthetic.cjs");

test("[compatibility] danh mục trung tính, đổi sang phiên duyệt mới", async ({page}) => {
  const details = [];
  const incompatible = [];
  page.on("request", (r) => {
    const path = new URL(r.url()).pathname;
    if (!path.startsWith("/api/v1/")) return;
    if (r.headers()["x-client-contract"] !== "dti-1.5") incompatible.push(path);
    if (path.includes("/assessments/")) details.push(r);
  });
  await page.goto("/");
  await expect(page.getByText(/Chọn người duyệt để xem điểm/)).toBeVisible();
  await expect(page.locator("#metaTicker")).toHaveCount(0);
  expect(details).toHaveLength(0);
  await page.getByRole("button", {name:"Chọn người duyệt"}).click();
  const viewer = "Thử nghiệm 15";
  await page.getByPlaceholder("Ví dụ CG01").fill(viewer);
  await page.getByRole("button",{name:"Lưu tên"}).click();
  await expect(page.locator("#metaTicker")).toBeVisible();
  expect(details.length).toBeGreaterThan(0);
  expect(details[0].headers()["x-dti-reviewer"]).toBe(encodeURIComponent(viewer));
  expect(incompatible).toEqual([]);
});
