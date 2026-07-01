const fs = require("fs");
const path = require("path");
const { pathToFileURL } = require("url");
const { chromium } = require("playwright");

async function main() {
  const [toolHtml, sourceHwpx, outputHwpx, screenshotPath] = process.argv.slice(2);
  if (!toolHtml || !sourceHwpx || !outputHwpx) {
    throw new Error("usage: node bookmark_with_playwright.js tool.html source.hwpx output.hwpx [screenshot.png]");
  }

  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 }, acceptDownloads: true });
  try {
    await page.goto(pathToFileURL(toolHtml).href, { waitUntil: "domcontentloaded", timeout: 120000 });
    const defaults = {
      returnChecked: await page.locator("#addReturnLinks").isChecked(),
      tocChecked: await page.locator("#linkTocItems").isChecked(),
    };

    await page.locator("#fileInput").setInputFiles(sourceHwpx);
    await page.locator("#analyzeBtn").click();
    await page.waitForFunction(
      () => Number(document.querySelector("#metricMatched")?.textContent || "0") > 0,
      null,
      { timeout: 120000 },
    );

    if (screenshotPath) {
      await page.screenshot({ path: screenshotPath, fullPage: true });
    }

    const metrics = {
      entries: await page.locator("#metricEntries").innerText(),
      toc: await page.locator("#metricToc").innerText(),
      matched: await page.locator("#metricMatched").innerText(),
      existingBookmarks: await page.locator("#metricBookmarks").innerText(),
    };

    const [download] = await Promise.all([
      page.waitForEvent("download", { timeout: 120000 }),
      page.locator("#processBtn").click(),
    ]);
    fs.mkdirSync(path.dirname(outputHwpx), { recursive: true });
    await download.saveAs(outputHwpx);
    const size = fs.statSync(outputHwpx).size;
    console.log(JSON.stringify({ defaults, metrics, outputHwpx, size }));
  } finally {
    await browser.close();
  }
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exit(1);
});

