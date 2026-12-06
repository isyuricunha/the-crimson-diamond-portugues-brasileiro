import assert from 'node:assert/strict';
import {createServer} from 'node:http';
import {readFile,stat,mkdir} from 'node:fs/promises';
import path from 'node:path';
import {fileURLToPath,pathToFileURL} from 'node:url';
import {chromium} from 'playwright';
import {verifyStarfield} from './starfield.mjs';

const folder=path.join(path.dirname(fileURLToPath(import.meta.url)),'..','_site');
const prefix='/the-crimson-diamond-portugues-brasileiro/';
const mime={'.html':'text/html','.json':'application/json','.svg':'image/svg+xml','.js':'text/javascript','.css':'text/css','.woff2':'font/woff2','.txt':'text/plain'};
const server=createServer(async(req,res)=>{
  try{
    const name=decodeURIComponent(new URL(req.url,'http://localhost').pathname);
    if(!name.startsWith(prefix))throw Error();
    let file=path.resolve(folder,name.slice(prefix.length));
    if(!file.startsWith(folder+path.sep)&&file!==folder)throw Error();
    if((await stat(file)).isDirectory())file=path.join(file,'index.html');
    res.setHeader('Content-Type',(mime[path.extname(file)]||'application/octet-stream'));res.end(await readFile(file));
  }catch{res.writeHead(404);res.end();}
});
await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
const url='http://127.0.0.1:'+server.address().port+prefix;
const contracts=JSON.parse(await readFile(path.join(folder,'yutheme/theme-contract.json'),'utf8'));
const {verifyTheme}=await import(pathToFileURL(path.join(folder,'yutheme/verify-theme.mjs')));
const shots=process.env.GUIDE_SCREENSHOTS;
if(shots)await mkdir(shots,{recursive:true});
let browser;
const errors=[];
try{
  browser=await chromium.launch({headless:true});
  for(const width of [1280,390,320]){
    const ctx=await browser.newContext({viewport:{width,height:width===1280?850:844},reducedMotion:'reduce'});
    const page=await ctx.newPage();
    page.on('pageerror',e=>errors.push(e.message));page.on('response',r=>{if(r.status()>=400)errors.push(r.url()+': '+r.status());});
    const route=async tail=>{await page.goto(url+tail);await page.evaluate(()=>document.fonts.ready);};
    const fit=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth), 'Overflow at '+width+': '+page.url());
    const a11y=async()=>{
      await page.addScriptTag({path:new URL('../node_modules/axe-core/axe.min.js',import.meta.url).pathname});
      const result=await page.evaluate(async()=>await axe.run(document,{runOnly:['wcag2a','wcag2aa','wcag21aa']}));
      assert.deepEqual(result.violations.map(x=>[x.id,x.nodes.map(y=>y.target)]),[], 'Accessibility '+page.url());
    };
    async function theme(panel,action,prop){
      const rendered=[['body','background-color','yu-bg-canvas'],[panel,'background-color','yu-bg-panel'],['h1','color','text-primary'],[action,prop,'action-primary']].map(([selector,property,role])=>({selector,property,role}));
      let result=await page.evaluate(verifyTheme,{contract:contracts,theme:'dark',rendered});
      assert.deepEqual(result.failures,[],'YuTheme '+page.url());assert(result.ok);
    }
    await route('');
    if(shots&&(width===1280||width===390))await page.screenshot({path:path.join(shots,'inicio-'+width+'.png'),fullPage:false});
    await page.keyboard.press('Tab');assert.equal(await page.locator(':focus').textContent(),'Pular para o conteúdo');
    await page.keyboard.press('Enter');assert.equal(await page.locator(':focus').getAttribute('id'),'conteudo');
    await theme('.searchline','.action','background-color');await fit();await a11y();
    await page.getByRole('searchbox').fill('gaveta');
    await page.getByRole('link',{name:/Cadê o mapa.*Capítulo/}).waitFor();await page.getByRole('link',{name:/Cadê o mapa.*Capítulo/}).click();
    assert.equal(new URL(page.url()).hash,'#mapa');
    for(let n=1;n<=7;n++){
      await route('capitulo-'+n+'/');await fit();
      const d=page.locator('.goal details').first();assert.equal(await d.getAttribute('open'),null);
      await d.locator('summary').focus();await page.keyboard.press('Enter');assert.equal(await d.getAttribute('open'),'');
      await theme('.goal details','.crumb a','color');await fit();
    }
    if(shots&&width===390)await page.screenshot({path:path.join(shots,'leitura-390.png'),fullPage:false});
    assert.equal(await page.locator('#respostas details').count(),20);
    await page.getByText('Qual documento sustenta a suspeita de fraude?').click();
    assert(await page.getByText('O testamento falso encontrado na pasta.').isVisible());
    await a11y();
    await route('comandos/');await theme('.searchline','.crumb a','color');
    await page.getByRole('searchbox').fill('galpao de jardinagem');
    const active=page.locator('.command:visible');assert.equal(await active.count(),1);
    assert(await active.locator('code',{hasText:'olhar galpão de jardinagem'}).isVisible());await fit();
    await page.getByRole('searchbox').fill('zzzzsemresultado');assert(await page.getByText('Nenhum comando.',{exact:false}).isVisible());
    await page.keyboard.press('Escape');assert.equal(await page.getByRole('searchbox').inputValue(),'');assert.equal(await page.locator('details[open]').count(),0);
    await page.locator('summary').first().click();await a11y();await fit();
    for(const extra of ['fontes/','evidencias/']){await route(extra);await fit();}
    await ctx.close();console.log('Chromium '+width+'px: routes, keyboard, spoilers, filters, YuTheme, reduced motion, accessibility passed');
  }
  await verifyStarfield(browser,url,folder,shots);
  const nojs=await browser.newContext({javaScriptEnabled:false});
  const p=await nojs.newPage();await p.goto(url+'capitulo-2/');
  await p.locator('summary').first().click();assert(await p.locator('details').first().locator('.fold').isVisible());
  await p.goto(url);assert.equal(await p.locator('.chaplist a').count(),7);
  assert.equal(await p.locator('#fundo-estrelado canvas').count(),0);await nojs.close();
  assert.deepEqual(errors,[]);
}finally{
  if(browser)await browser.close();
  await new Promise(resolve=>server.close(resolve));
}
