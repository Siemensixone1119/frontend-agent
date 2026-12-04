// Test an explicitly reviewed, already running loopback application. Does not start project scripts.
'use strict';
const { chromium } = require('playwright');
const { AxeBuilder } = require('@axe-core/playwright');
const { expect } = require('@playwright/test');
const fs = require('node:fs');
const path = require('node:path');
const { randomUUID } = require('node:crypto');
async function main() {
  const [addr, expectedDir] = process.argv.slice(2);
  if (!addr) throw Error('node qa/check-page.cjs http://127.0.0.1:PORT/path [approved-png-directory]');
  const url = new URL(addr);
  if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || url.username || url.password || url.search || url.hash) throw Error('Требуется loopback URL без секретов или query/fragment.');
  const root=path.resolve(__dirname,'../runs'); fs.mkdirSync(root,{recursive:true,mode:0o700});
  if (fs.lstatSync(root).isSymbolicLink()) throw Error('Ссылка вместо runs');
  const dest=path.join(root,'visual-'+randomUUID()); fs.mkdirSync(dest,{mode:0o700});
  const browser=await chromium.launch({executablePath:process.env.QA_CHROME}); const report=[];
  try {
    for (const [width,height] of [[375,812],[1024,768]]) {
      const ctx=await browser.newContext({viewport:{width,height},deviceScaleFactor:1,locale:'ru-RU',timezoneId:'UTC',colorScheme:'light',reducedMotion:'reduce',serviceWorkers:'block'});
      await ctx.route('**/*',r=>new URL(r.request().url()).origin===url.origin && ['GET','HEAD'].includes(r.request().method()) ? r.continue() : r.abort());
      await ctx.routeWebSocket('**/*',ws=>ws.close());
      const page=await ctx.newPage(); const errors=[]; page.on('pageerror',()=>errors.push('pageerror'));
      const response=await page.goto(url.href,{waitUntil:'load',timeout:15000}); await page.evaluate(()=>document.fonts.ready);
      const png=await page.screenshot({path:path.join(dest,`${width}.png`),animations:'disabled',caret:'hide'});
      const violations=(await new AxeBuilder({page}).analyze()).violations.map(v=>v.id);
      const overflow=await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth);
      let comparison='not-run';
      if (expectedDir) {
        const expected=path.join(expectedDir,`${width}.png`);
        if (!fs.existsSync(expected)) comparison='missing-reference';
        else {
          // Decoded RGBA comparison in browser: ignore PNG encoding/metadata, not pixel or dimension changes.
          comparison=await page.evaluate(async ([a,b])=>{
            async function pixels(s){const binary=Uint8Array.from(atob(s),c=>c.charCodeAt(0));const image=await createImageBitmap(new Blob([binary],{type:'image/png'}));const canvas=new OffscreenCanvas(image.width,image.height);const c=canvas.getContext('2d');c.drawImage(image,0,0);return [image.width,image.height,c.getImageData(0,0,image.width,image.height).data];}
            const [x,y]=await Promise.all([pixels(a),pixels(b)]); if(x[0]!==y[0]||x[1]!==y[1])return 'different-size'; let diff=0; for(let i=0;i<x[2].length;i+=4) if(x[2][i]!==y[2][i]||x[2][i+1]!==y[2][i+1]||x[2][i+2]!==y[2][i+2]||x[2][i+3]!==y[2][i+3]) diff++;return diff===0?'matched':`different-pixels:${diff}`;
          },[png.toString('base64'),fs.readFileSync(expected).toString('base64')]);
        }
      }
      report.push({width,height,http:response?.status(),browser:browser.version(),violations,overflow,errors,comparison}); await ctx.close();
    }
  } finally { await browser.close(); fs.writeFileSync(path.join(dest,'report.json'),JSON.stringify(report,null,2)); console.log(dest); }
  expect(report).toHaveLength(2); for (const r of report) { expect(r.http).toBeLessThan(400); expect(r.errors).toEqual([]); expect(r.violations).toEqual([]); expect(r.overflow).toBe(false); if(expectedDir) expect(r.comparison).toBe('matched'); }
}
main().catch(e=>{console.error(e.message);process.exitCode=1;});
