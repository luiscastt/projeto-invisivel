import {chromium} from 'playwright';
import assert from 'node:assert/strict';
const browser=await chromium.launch({headless:true});
const context=await browser.newContext({viewport:{width:1440,height:1000}});
const page=await context.newPage(), errors=[];
page.on('pageerror',e=>errors.push(e.message));
const base=process.env.E2E_BASE_URL || 'http://127.0.0.1:8001';
async function visit(path){await page.goto(base+path);await page.locator('main').waitFor();}
try{
 const initialPublic=await(await context.request.get(base+'/api/v1/issues')).json();
 const officialBaseline=initialPublic.total;
 assert(officialBaseline>0,'Real official complaints must populate the initial database');
 await visit('/');await page.getByText('520.653 pessoas',{exact:true}).first().waitFor();
 await page.locator('.map-canvas canvas').waitFor();
 assert((await page.locator('.map-canvas').boundingBox()).height>250,'MapLibre canvas must have a visible container');
 console.log('PASS dashboard + official indicators + map dimensions');
 const officialPage=await(await context.request.get(base+'/api/v1/issues?municipality=3205002&origin=official&page_size=1')).json();
 assert(officialPage.total>0);const official=officialPage.items[0];
 assert.equal(official.latitude,null);assert.equal(official.longitude,null);assert(official.official_records_count>0);
 await visit('/problemas/'+official.id);await page.getByRole('heading',{name:official.title,exact:true}).waitFor();
 await page.getByText('Município informado pela fonte; endereço não disponível. Encerramento da manifestação não comprova solução.',{exact:true}).waitFor();
 console.log('PASS real initial official dossiers + private-free metadata + no fabricated coordinates');
 assert.equal(await page.getByRole('link',{name:'Entre para votar'}).count(),0);
 for(const path of ['/auth/config','/simulations','/me/reports','/admin/moderation']) {
  assert.equal((await context.request.get(base+'/api/v1'+path)).status(),404,path);
 }
 assert.equal((await context.request.post(base+'/api/v1/reports',{data:{}})).status(),405);
 await visit('/participar');await page.getByRole('heading',{name:'Canais oficiais',exact:true}).waitFor();
 console.log('PASS public consultation and retired account/simulation routes');
 for(const route of ['/explorar','/problemas','/fontes','/dados','/metodologia','/sobre','/privacidade']){await visit(route);assert(!(await page.getByRole('heading',{name:'Algo não saiu como esperado'}).count()),route)}
 await visit('/dados');await page.getByRole('heading',{name:'Saúde · Serra',exact:true}).waitFor();await page.getByRole('tab',{name:'Educação',exact:true}).click();await page.getByRole('heading',{name:'Educação · Serra',exact:true}).waitFor();await page.getByRole('tab',{name:'Saneamento',exact:true}).click();await page.getByRole('heading',{name:'SINISA · Gestão Municipal',exact:true}).waitFor();await page.getByRole('tab',{name:'Ouvidoria',exact:true}).click();await page.getByRole('heading',{name:/^Ouvidoria estadual/}).waitFor();
 await page.getByRole('heading',{name:'Fala.BR · reclamações a órgãos federais'}).waitFor();
 await page.getByRole('link',{name:'Dados abertos da CGU'}).waitFor();
 await page.getByRole('tab',{name:'Educação',exact:true}).click();
 await page.getByLabel('Rede de ensino').selectOption('municipal');
 assert(await page.getByText('Rede municipal',{exact:true}).count()>1);
 await page.getByRole('tab',{name:'Obras',exact:true}).click();
 await page.getByLabel('Situação da obra').selectOption('planning');
 assert(await page.getByText('Em planejamento',{exact:true}).count()>1);
 await page.getByRole('tab',{name:'Repasses federais',exact:true}).click();
 await page.getByText(/Convênios são acordos que permitem à União repassar dinheiro/).waitFor();
 console.log('PASS official health, education, SINISA and state/federal ombudsman context');
 await visit('/');await page.setViewportSize({width:390,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await page.screenshot({path:'work/mobile-final.png',fullPage:true});
 await page.setViewportSize({width:1440,height:1000});await page.screenshot({path:'work/desktop-final.png',fullPage:true});
 await page.evaluate(()=>navigator.serviceWorker.ready);await page.reload();await page.evaluate(()=>navigator.serviceWorker.ready);const cache=await page.evaluate(async()=>{let keys=[];for(const name of await caches.keys())for(const req of await(await caches.open(name)).keys())keys.push(new URL(req.url).pathname);return keys});assert(cache.length>5);assert(cache.every(p=>!p.startsWith('/api')));await context.setOffline(true);await page.reload();await page.getByText('INVISIVEL',{exact:true}).first().waitFor();await context.setOffline(false);
 assert.deepEqual(errors,[]);console.log('PASS mobile layout + public routes + offline PWA + no private cache + zero page errors');
}catch(e){await page.screenshot({path:'work/e2e-failure.png',fullPage:true});console.log('PAGE',await page.locator('body').innerText());throw e}
finally{await browser.close()}
