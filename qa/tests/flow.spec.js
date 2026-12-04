const {test, expect} = require('./context');
const {AxeBuilder} = require('@axe-core/playwright');
test('Обязательное поле и отправка с клавиатуры', async ({page}) => {
  const input = page.getByLabel('Код заявки');
  await page.getByRole('button').click(); await expect(input).toBeFocused();
  await expect(page.getByRole('status')).toBeEmpty();
  await input.fill('TEST-1'); await input.press('Enter');
  await expect(page.getByRole('status')).toHaveText('Заявка проверена');
});
test('Доступность формы', async ({page}) => {
  const {violations} = await new AxeBuilder({page}).analyze();
  expect(violations).toEqual([]);
});
