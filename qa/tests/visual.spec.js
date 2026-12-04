const {test, expect} = require('./context');
test('Исходное состояние', async ({page}) => {
  await page.evaluate(() => document.fonts.ready);
  await expect(page).toHaveScreenshot('form.png', {animations:'disabled', maxDiffPixels:0, threshold:0});
});
