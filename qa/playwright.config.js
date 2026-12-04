const { defineConfig } = require('@playwright/test');
module.exports = defineConfig({
  testDir: './tests', workers: 1, retries: 0, updateSnapshots: 'none',
  snapshotPathTemplate: '{testDir}/baselines/{projectName}/{arg}{ext}',
  use: { browserName: 'chromium', launchOptions: { executablePath: process.env.QA_CHROME },
    locale: 'ru-RU', timezoneId: 'UTC', colorScheme: 'light', reducedMotion: 'reduce', deviceScaleFactor: 1 },
  projects: [{ name: 'desktop', use: { viewport: {width: 1024,height: 768} } },
             { name: 'mobile', use: { viewport: {width: 375,height: 812} } }],
});
