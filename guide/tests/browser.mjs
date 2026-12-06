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
    await page.getByRole('link',{name:'Perguntas finais',exact:true}).click();
    assert.equal(new URL(page.url()).hash,'#respostas');
    const spoiler=page.locator('#respostas details.gabarito');
    const item=page.getByText('Qual documento sustenta a suspeita de fraude?');
    assert.equal(await spoiler.locator('details').count(),20);
    assert(!await item.isVisible(), 'Question text must stay hidden until opt-in');
    const prompt=spoiler.locator(':scope > summary');
    await prompt.focus();
    await page.keyboard.press('Tab');
    assert(!await page.locator('#respostas .fold :focus').count(), 'Hidden question must not receive focus');
    await prompt.focus();await page.keyboard.press('Enter');
    await item.click();
    assert(await page.getByText('O testamento falso encontrado na pasta.').isVisible());
    await a11y();
    await route('comandos/');await theme('.searchline','.crumb a','color');
    await page.getByRole('searchbox').fill('galpao de jardinagem');
    const active=page.locator('.command:visible');assert.equal(await active.count(),1);
    assert(await active.locator('code',{hasText:'olhar galpão de jardinagem'}).isVisible());await fit();
    await page.getByRole('searchbox').fill('zzzzsemresultado');assert(await page.getByText('Nenhum comando.',{exact:false}).isVisible());
    await page.keyboard.press('Escape');assert.equal(await page.getByRole('searchbox').inputValue(),'');assert.equal(await page.locator('details[open]').count(),0);
    await page.locator('summary').first().click();await a11y();await fit();
    const commandSearch=page.getByRole('searchbox');
    const historical=page.locator('#c6-05 .command-history');
    await commandSearch.fill('dig with trowel');
    assert(await historical.getByText('dig with trowel',{exact:true}).isVisible(), 'A matched historical command must be visible');
    assert(await historical.getByText('v1.0.12',{exact:true}).first().isVisible());
    assert.equal(await page.locator('.command-history[open]').count(),1);
    const historicalSource=historical.getByRole('link',{name:'Fonte de dig with trowel',exact:true});
    for(let tab=0;tab<12;tab++){
      await page.keyboard.press('Tab');
      if(await historicalSource.evaluate(link=>link===document.activeElement))break;
    }
    assert(await historicalSource.evaluate(link=>link===document.activeElement), 'Historical source must be reachable by Tab');
    await commandSearch.focus();await page.keyboard.press('Escape');
    assert.equal(await historical.getAttribute('open'),null);
    const chapterSummary=page.locator('.cmd-group').nth(5).locator(':scope > summary');
    await chapterSummary.click();
    await historical.locator('summary').click();
    await commandSearch.fill('dig with trowel');
    await page.keyboard.press('Escape');
    assert(await historical.getByText('dig with trowel',{exact:true}).isVisible(), 'A manually opened command must stay open after clearing');
    await historical.locator('summary').click();await chapterSummary.click();
    await page.getByRole('searchbox').fill('cavar com pazinha');
    const mine=page.locator('#c6-05');
    const history=mine.locator('.command-history');
    assert(await mine.locator('.variant:visible').getByText('v1.0.13',{exact:true}).isVisible());
    assert(await mine.locator('.state-gameplay:visible').isVisible());
    assert(await mine.getByText('(Candidata equivalente)',{exact:true}).isVisible());
    assert(!await mine.locator('.state-rejected').isVisible());
    await history.locator('summary').click();
    assert(await history.locator('.state-rejected').isVisible());
    assert(await history.getByText('dig with trowel',{exact:true}).isVisible());
    await a11y();await fit();
    if(shots&&(width===1280||width===390))await mine.screenshot({path:path.join(shots,'comando-mina-'+width+'.png')});
    await mine.locator('.variant:visible').getByRole('link',{name:'Fonte de cavar com pazinha',exact:true}).first().click();
    assert.equal(new URL(page.url()).hash,'#v1013-c6-05');
    assert(await page.locator('#v1013-c6-05 .fold').isVisible());await a11y();await fit();
    await route('comandos/');
    await page.getByRole('searchbox').fill('pular');
    assert(await page.locator('#c7-03 .variant:visible').getByText('pular',{exact:true}).isVisible());
    assert(!await page.locator('#c7-03 .state-rejected').isVisible());
    await page.locator('#c7-03 .command-history summary').click();
    assert(await page.locator('#c7-03 .state-rejected').isVisible());
    assert(await page.locator('#c7-03 code[lang=en]',{hasText:'skip'}).isVisible());
    await page.getByRole('searchbox').fill('dispensar provas');
    const interview=page.locator('#c7-04');
    assert(await interview.locator('.variant:visible').getByText('PASSAR',{exact:true}).isVisible());
    assert(await interview.locator('.variant:visible').getByText('NO',{exact:true}).isVisible());
    assert(!await interview.locator('.state-reference').isVisible());
    for(const extra of ['fontes/','evidencias/']){await route(extra);await fit();}
    await ctx.close();console.log('Chromium '+width+'px: routes, keyboard, spoilers, filters, YuTheme, reduced motion, accessibility passed');
  }
  await verifyStarfield(browser,url,folder,shots);
  const nojs=await browser.newContext({javaScriptEnabled:false});
  const p=await nojs.newPage();await p.goto(url+'capitulo-2/');
  await p.locator('summary').first().click();assert(await p.locator('details').first().locator('.fold').isVisible());
  await p.goto(url+'capitulo-7/#respostas');
  const spoiler=p.locator('#respostas details.gabarito');
  const question=p.getByText('Qual documento sustenta a suspeita de fraude?');
  assert(!await question.isVisible(), 'Direct link must not reveal spoilers without JS');
  await spoiler.locator(':scope > summary').click();
  await question.click();
  assert(await p.getByText('O testamento falso encontrado na pasta.').isVisible());
  await p.goto(url);assert.equal(await p.locator('.chaplist a').count(),7);
  assert.equal(await p.locator('#fundo-estrelado canvas').count(),0);await nojs.close();
  assert.deepEqual(errors,[]);
}finally{
  if(browser)await browser.close();
  await new Promise(resolve=>server.close(resolve));
}
