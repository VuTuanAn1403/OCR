// A missing prerequisite must not turn a mandatory browser case into a pass.
module.exports = class RequiredTests {
  onBegin(config, suite) {
    this.tests = suite.allTests();
    console.log("Playwright output:", config.projects[0].outputDir);
  }

  async onEnd() {
    if (process.argv.includes("--list")) return;
    const problems = [];
    let passed = 0,
      skipped = 0;
    for (const test of this.tests) {
      if (test.outcome() === "skipped") {
        skipped++;
        problems.push("Skipped " + test.title);
      } else if (test.expectedStatus === "failed") {
        problems.push("Expected failure is forbidden: " + test.title);
      } else if (test.outcome() === "expected") {
        passed++;
      }
    }
    if (process.env.CI && process.env.DTI_PHASE2 === "1") {
      for (const title of [
        "Save, reload and confirm one recovered draft",
        "Open a report after a retry finishes before the first poll",
        "Retry after a lost save detects discard by another session",
      ]) {
        if (!this.tests.some((t) => t.title === title))
          problems.push("Missing mandatory phase two test: " + title);
      }
    } else if (process.env.CI) {
      for (const id of [
        "diagram",
        "dashboard",
        "tabs",
        "weights",
        "preview",
        "blind",
        "F2",
        "navigation",
        "compatibility",
      ]) {
        if (!this.tests.some((t) => t.title.startsWith("[" + id + "]")))
          problems.push("Missing mandatory test: " + id);
      }
    }
    console.log(`E2E: passed=${passed}, skipped=${skipped}`);
    if (problems.length) {
      console.error(problems.join("\n"));
      return { status: "failed" };
    }
  }
};
