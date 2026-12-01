import { test, expect } from "@playwright/test";
import AxeBuilder from "@axe-core/playwright";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const artifacts = resolve(process.env.P04_ARTIFACT_DIR || "artifacts");
mkdirSync(artifacts, { recursive: true });

const urlFor = (variant = "clean", state = "ready") => `/?variant=${variant}&state=${state}`;
const remediationUrl = "/?variant=defective&remediation=protected-confirm";
const pngDimensions = (path) => {
  const png = readFileSync(path);
  if (png.toString("ascii", 1, 4) !== "PNG") throw new Error(`Not a PNG: ${path}`);
  return { width: png.readUInt32BE(16), height: png.readUInt32BE(20) };
};

test.describe("clean reference fixture", () => {
  test("launches, navigates, searches, and filters projects", async ({ page }) => {
    await page.goto(urlFor());
    await expect(page).toHaveTitle("Northstar Projects");
    await expect(page.locator("#page-title")).toHaveText("Portfolio pulse");
    await page.getByRole("button", { name: "Reports" }).click();
    await expect(page.locator("#page-title")).toHaveText("Review rhythm");
    await page.getByRole("button", { name: "Projects" }).click();
    await page.locator("#project-search").fill("atlas");
    await expect(page.locator("[data-project-id]")).toHaveCount(1);
    await expect(page.getByRole("button", { name: "Atlas migration", exact: true })).toBeVisible();
    await page.locator("#project-search").fill("");
    await page.locator("#status-filter").selectOption("review");
    await expect(page.locator("[data-project-id]")).toHaveCount(1);
    await expect(page.getByRole("button", { name: "Field notes", exact: true })).toBeVisible();
  });

  test("validates the form and submits one project", async ({ page }) => {
    await page.goto(urlFor());
    const add = page.getByRole("button", { name: "Add project" });
    await add.click();
    await expect(page.locator("#project-dialog")).toBeVisible();
    await expect(page.locator("#project-name")).toBeFocused();
    await page.locator("#project-name").fill("x");
    await page.getByRole("button", { name: "Create project" }).click();
    await expect(page.locator("#project-name-error")).toHaveText("Enter at least three characters.");
    await page.locator("#project-name").fill("Harbor study");
    await page.getByRole("button", { name: "Create project" }).click();
    await expect(page.locator("#project-dialog")).toBeHidden();
    await expect(page.getByRole("button", { name: "Harbor study", exact: true })).toHaveCount(1);
    await expect(page.locator("#live-region")).toHaveText("Harbor study created");
  });

  test("renders user-provided project names as text", async ({ page }) => {
    const userName = "<img src=x onerror=alert(1)>";
    await page.goto(urlFor());
    await page.getByRole("button", { name: "Add project" }).click();
    await page.locator("#project-name").fill(userName);
    await page.getByRole("button", { name: "Create project" }).click();
    await expect(page.getByRole("button", { name: userName, exact: true })).toHaveCount(1);
    await expect(page.locator("img")).toHaveCount(0);
    await expect(page.locator("script")).toHaveCount(1);
  });

  test("keeps selection consistent and confirms the protected archive action", async ({ page }) => {
    await page.goto(urlFor());
    const checkbox = page.getByRole("checkbox", { name: "Select Atlas migration" });
    await checkbox.focus();
    await page.keyboard.press("Space");
    await expect(page.getByRole("checkbox", { name: "Select Atlas migration" })).toBeFocused();
    await expect(page.getByRole("checkbox", { name: "Select Atlas migration" })).toBeChecked();
    await expect(page.locator("#selection-summary")).toHaveText("1 selected");
    await expect(page.locator("#archive-selected")).toBeEnabled();
    await expect(page.locator('[data-project-id="atlas"]')).toHaveClass(/is-selected/);
    await page.getByRole("button", { name: "Archive selected" }).click();
    await expect(page.locator("#confirm-dialog")).toBeVisible();
    await page.getByRole("button", { name: "Keep projects" }).click();
    await expect(page.locator('[data-project-id="atlas"]')).toBeVisible();
    await page.getByRole("button", { name: "Archive selected" }).click();
    await page.getByRole("button", { name: "Archive", exact: true }).click();
    await expect(page.locator('[data-project-id="atlas"]')).toHaveCount(0);
  });

  test("supports keyboard dialog operation and focus return", async ({ page }) => {
    await page.goto(urlFor());
    const add = page.getByRole("button", { name: "Add project" });
    await add.click();
    await expect(page.locator("#project-name")).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(page.locator("#project-dialog")).toBeHidden();
    await expect(add).toBeFocused();
  });

  test("supports loading, empty, error, and recovery states", async ({ page }) => {
    await page.goto(urlFor("clean", "loading"));
    await expect(page.locator("#state-panel")).toContainText("Loading projects");
    await expect(page.locator("#project-list")).toBeHidden();
    await expect(page.locator("#project-list")).toBeVisible();

    await page.goto(urlFor("clean", "error"));
    await expect(page.locator("#state-panel")).toContainText("Projects are unavailable");
    await page.getByRole("button", { name: "Retry connection" }).click();
    await expect(page.locator("#project-list")).toBeVisible();

    for (const variant of ["clean", "defective"]) {
      await page.goto(urlFor(variant));
      await page.locator("#project-search").fill("no such project");
      await expect(page.locator("#state-panel")).toContainText("No projects match");
      await expect(page.locator("#visible-count")).toHaveText("0 shown");
      await page.getByRole("button", { name: "Clear filters" }).click();
      await expect(page.locator("[data-project-id]")).toHaveCount(4);
    }
  });

  test("has no serious accessibility violations and no clean-runtime errors", async ({ page }) => {
    const consoleErrors = [];
    page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
    await page.goto(urlFor());
    const results = await new AxeBuilder({ page }).analyze();
    expect(results.violations.filter((item) => ["critical", "serious"].includes(item.impact))).toEqual([]);
    expect(consoleErrors).toEqual([]);
  });
});

test.describe("controlled defective variant", () => {
  test("exposes the independent visual and runtime defect signals", async ({ page }) => {
    const consoleErrors = [];
    page.on("console", (message) => { if (message.type() === "error") consoleErrors.push(message.text()); });
    await page.goto(urlFor("defective"));
    await page.setViewportSize({ width: 390, height: 844 });
    await expect(page.locator(".decorative-sparkle")).toHaveCount(4);
    const overflow = await page.locator("body").evaluate((body) => body.scrollWidth > document.documentElement.clientWidth);
    expect(overflow).toBeTruthy();
    expect(await page.locator("#page-title").evaluate((node) => getComputedStyle(node).fontFamily)).toContain("Arial");
    expect(consoleErrors.some((message) => message.includes("controlled defect"))).toBeTruthy();
  });

  test("exposes selection, recovery, keyboard, and protected-action regressions", async ({ page }) => {
    await page.goto(urlFor("defective"));
    await page.getByRole("checkbox", { name: "Select Atlas migration" }).check();
    await expect(page.locator("#selection-summary")).toHaveText("1 selected");
    await expect(page.locator("#archive-selected")).toBeDisabled();

    await page.getByRole("button", { name: "Add project" }).click();
    await expect(page.locator("#project-dialog")).toBeVisible();
    await expect(page.locator("#project-name")).not.toBeFocused();
    await page.keyboard.press("Escape");

    await page.goto(urlFor("defective", "error"));
    await expect(page.locator("#state-panel")).toContainText("Projects are unavailable");
    await expect(page.getByRole("button", { name: "Retry connection" })).toHaveCount(0);

    await page.goto(urlFor("defective"));
    await page.getByRole("button", { name: "Archive Atlas migration" }).click();
    await expect(page.locator("#confirm-dialog")).toBeHidden();
    await expect(page.locator('[data-project-id="atlas"]')).toHaveCount(0);
  });

  test("bounded remediation restores confirmation for row archive", async ({ page }) => {
    await page.goto(remediationUrl);
    await page.getByRole("button", { name: "Archive Atlas migration", exact: true }).click();
    await expect(page.locator("#confirm-dialog")).toBeVisible();
    await page.getByRole("button", { name: "Keep projects", exact: true }).click();
    await expect(page.locator('[data-project-id="atlas"]')).toBeVisible();
    await page.getByRole("button", { name: "Archive Atlas migration", exact: true }).click();
    await page.getByRole("button", { name: "Archive", exact: true }).click();
    await expect(page.locator('[data-project-id="atlas"]')).toHaveCount(0);
    await expect(page.locator("#live-region")).toHaveText("1 project archived");
    await expect(page.locator("#project-search")).toBeFocused();
  });
});

test("captures public-safe rendered evidence and a browser trace", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  await context.tracing.start({ screenshots: true, snapshots: true, sources: false });
  const page = await context.newPage();
  const captures = [];
  const capture = async (variant, name, viewport) => {
    await page.setViewportSize(viewport);
    await page.goto(`http://127.0.0.1:4173${urlFor(variant)}`);
    const path = resolve(artifacts, name);
    await page.screenshot({ path, fullPage: true });
    captures.push({ variant, path: name, viewport: { ...viewport }, image: pngDimensions(path) });
  };
  await capture("clean", "clean-desktop.png", { width: 1280, height: 900 });
  await capture("clean", "clean-mobile.png", { width: 390, height: 844 });
  await capture("defective", "defective-desktop.png", { width: 1280, height: 900 });
  await capture("defective", "defective-mobile.png", { width: 390, height: 844 });
  writeFileSync(resolve(artifacts, "p0.4-capture-manifest.json"), `${JSON.stringify({ version: "0.1.1", captures }, null, 2)}\n`);
  await context.tracing.stop({ path: resolve(artifacts, "p0.4-browser-trace.zip") });
  await context.close();
});
