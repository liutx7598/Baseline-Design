import assert from "node:assert/strict";
import { chromium } from "playwright";

const appUrl = process.env.APP_URL ?? "http://127.0.0.1:5173/";
const cases = [
  { name: "desktop", viewport: { width: 1440, height: 900 } },
  { name: "mobile", viewport: { width: 390, height: 844 } }
];

const browser = await chromium.launch({ headless: true });
try {
  for (const testCase of cases) {
    const page = await browser.newPage({ viewport: testCase.viewport });
    await page.goto(appUrl, { waitUntil: "load" });
    await page.waitForSelector("canvas", { timeout: 10000 });
    await page.waitForTimeout(1400);

    const stats = await canvasStats(page);
    assert.ok(stats, "canvas should exist");
    assert.ok(stats.width >= 300 && stats.height >= 250, `${testCase.name} canvas should have usable dimensions`);
    assert.ok(stats.dataUrlLength > 12000, `${testCase.name} canvas should contain image data`);
    assert.ok(stats.uniqueBuckets > 12, `${testCase.name} canvas should have varied pixels`);
    assert.ok(stats.coloredSamples > 80, `${testCase.name} canvas should include rendered model pixels`);
    assert.equal(stats.title, "P1-C012 论文算例");
    assert.equal(stats.cargoRows, 100);

    await page.screenshot({ path: `verification-${testCase.name}.png`, fullPage: true });

    if (testCase.name === "desktop") {
      await page.selectOption("#scenarioSelect", "custom");
      await page.fill('[data-config-path="hold.length"]', "1800");
      await page.fill('[data-config-path="hold.width"]', "900");
      await page.fill('[data-config-path="hold.height"]', "650");
      await page.fill('[data-config-path="cargoTypes.0.quantity"]', "5");
      await page.fill('[data-config-path="cargoTypes.1.quantity"]', "4");
      await page.fill('[data-config-path="cargoTypes.2.quantity"]', "3");
      await page.click("#applyCustomBtn");
      await page.waitForTimeout(900);
      const customStats = await page.evaluate(() => ({
        title: document.querySelector("#viewerTitle")?.textContent,
        rows: document.querySelectorAll(".cargo-row").length,
        portButtons: [...document.querySelectorAll("#portFilter button")].map((node) => node.textContent),
        holdText: document.querySelector("#selectionPanel")?.textContent,
        canvasDataLength: document.querySelector("canvas")?.toDataURL("image/png").length
      }));
      assert.equal(customStats.title, "自定义三类货物");
      assert.equal(customStats.rows, 12);
      assert.ok(customStats.portButtons.includes("P1"));
      assert.ok(customStats.holdText.includes("1,800 x 900 x 650"));
      assert.ok(customStats.canvasDataLength > 12000);
      await page.evaluate(() => {
        const panel = document.querySelector(".panel-scroll");
        if (panel) panel.scrollTop = 0;
      });
      await page.waitForTimeout(200);
      await page.screenshot({ path: "verification-custom.png", fullPage: true });
    }

    await page.close();
    console.log(`${testCase.name} visual check passed`, stats);
  }
} finally {
  await browser.close();
}

async function canvasStats(page) {
  return page.evaluate(() => {
    const canvas = document.querySelector("canvas");
    if (!canvas) return null;
    const copy = document.createElement("canvas");
    copy.width = canvas.width;
    copy.height = canvas.height;
    const context = copy.getContext("2d", { willReadFrequently: true });
    context.drawImage(canvas, 0, 0);
    const image = context.getImageData(0, 0, copy.width, copy.height).data;
    const seen = new Set();
    let coloredSamples = 0;
    const step = Math.max(4, Math.floor(Math.sqrt((copy.width * copy.height) / 1600)));
    for (let y = 0; y < copy.height; y += step) {
      for (let x = 0; x < copy.width; x += step) {
        const offset = (y * copy.width + x) * 4;
        const r = image[offset];
        const g = image[offset + 1];
        const b = image[offset + 2];
        seen.add(`${r >> 4}-${g >> 4}-${b >> 4}`);
        if (Math.abs(r - 240) + Math.abs(g - 244) + Math.abs(b - 243) > 32) {
          coloredSamples += 1;
        }
      }
    }
    return {
      width: canvas.width,
      height: canvas.height,
      dataUrlLength: canvas.toDataURL("image/png").length,
      uniqueBuckets: seen.size,
      coloredSamples,
      title: document.querySelector("#viewerTitle")?.textContent,
      cargoRows: document.querySelectorAll(".cargo-row").length
    };
  });
}
