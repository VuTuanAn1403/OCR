import assert from "node:assert/strict";
import test from "node:test";
import { fmt, label } from "../src/shared/api/format.ts";
test("Giữ trống khi khuyết dữ liệu và hiển thị điểm 0 riêng", () => {
  assert.equal(fmt(null), "—");
  assert.equal(fmt(0), "0,00");
  assert.equal(fmt(200 / 3), "66,67");
});
test("Gắn trạng thái cho trọng số", () => {
  assert.equal(label("PROVISIONAL"), "Điểm tạm");
  assert.equal(label("FROZEN_PILOT"), "Thử nghiệm");
});
