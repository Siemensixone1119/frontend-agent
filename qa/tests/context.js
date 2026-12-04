const {test: base, expect} = require('@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const test = base.extend({page: async ({page}, use) => {
  const url = 'http://fixture.test/';
  await page.route('**/*', route => route.request().url() === url ? route.fulfill({contentType:'text/html; charset=utf-8',body:fs.readFileSync(path.join(__dirname,'../fixtures/index.html'))}) : route.abort());
  await page.goto(url); await use(page);
}});
module.exports = {test, expect};
