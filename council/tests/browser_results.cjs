const assert = require("node:assert/strict");
const fs = require("node:fs");
const {chromium} = require(process.argv[2]);
const [origin, project] = process.argv.slice(3);
const cookie = fs.readFileSync(0, "utf8");

(async () => {
  const browser = await chromium.launch({headless:true, executablePath:process.env.OPPENCOUNCIL_CHROMIUM});
  try {
    const context = await browser.newContext({viewport:{width:390, height:844}});
    const [name, ...parts] = cookie.split("=");
    await context.addCookies([{name, value:parts.join("="), url:origin}]);
    const page = await context.newPage();
    page.setDefaultTimeout(8000);
    const errors = [];
    page.on("pageerror", error => errors.push(error.message));
    await page.goto(origin);
    await page.locator('a[href="/projects/' + project + '/results"]').click();
    await page.locator("#read-plan").click();
    await page.locator("#approve-plan").waitFor({state:"visible"});
    assert.match(await page.locator("#manuscript").innerText(), /Research plan/);
    await page.locator("#approve-plan").click();
    await page.waitForFunction(() => document.querySelector("#protocol").textContent.includes("2"));
    await page.locator("#run").selectOption("first");
    await page.locator("#preview").click();
    await page.locator("#confirm").waitFor();
    assert.match(await page.locator("#current").innerText(), /尚未采纳/);
    await page.locator("#candidate summary").filter({hasText:"figures/risk.svg"}).click();
    await page.waitForFunction(() => document.querySelector("#candidate img")?.naturalWidth === 100);
    await page.locator("#confirm").click();
    await page.waitForFunction(() => document.querySelector("#current").textContent.includes("first"));
    await page.locator("#run").selectOption("second");
    await page.locator("#preview").click();
    await page.locator("#confirm").waitFor();
    assert.match(await page.locator("#current").innerText(), /first/);
    await page.locator("#confirm").click();
    await page.waitForFunction(() => document.querySelector("#current").textContent.includes("second"));
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
    assert.deepEqual(errors, []);
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
