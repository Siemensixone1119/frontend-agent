'use strict';
const { chromium, expect }=require('@playwright/test');
const fs=require('node:fs/promises'), path=require('node:path');
(async()=>{ const b=await chromium.launch({executablePath:process.env.QA_CHROME});try{
 const p=await b.newPage(); const names={'/':'index.html','/app.js':'app.js','/style.css':'style.css'};
 await p.route('**/*',async r=>{const u=new URL(r.request().url());const name=names[u.pathname];if(u.origin!=='http://counter.test'||!Object.hasOwn(names,u.pathname))return r.abort();return r.fulfill({contentType:{'index.html':'text/html; charset=utf-8','app.js':'text/javascript','style.css':'text/css'}[name],body:await fs.readFile(path.join(__dirname,'../examples/page-counter',name))});});
 await p.goto('http://counter.test/');const s=p.getByRole('status');await expect(s).toHaveText('0'); const add=p.getByRole('button',{name:'Добавить'});await add.click();await add.press('Enter');await expect(s).toHaveText('2');await p.getByRole('button',{name:'Сбросить'}).click();await expect(s).toHaveText('0');console.log('PASS: счётчик 0 → 2 → 0');
 } finally {await b.close();}})().catch(e=>{console.error(e.message);process.exitCode=1;});
