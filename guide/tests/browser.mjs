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
    await page.getByRole('link',{name:/Onde encontro o mapa.*Capítulo/}).waitFor();await page.getByRole('link',{name:/Onde encontro o mapa.*Capítulo/}).click();
    assert.equal(new URL(page.url()).hash,'#mapa');
    for(let n=1;n<=7;n++){
      await route('capitulo-'+n+'/');await fit();
      const d=page.locator('.goal details').first();assert.equal(await d.getAttribute('open'),null);
      await d.locator('summary').focus();await page.keyboard.press('Enter');assert.equal(await d.getAttribute('open'),'');
      await theme('.goal details','.crumb a','color');await fit();
    }
    if(shots&&width===390)await page.screenshot({path:path.join(shots,'leitura-390.png'),fullPage:false});
    await page.getByRole('link',{name:'Perguntas do final',exact:true}).click();
    assert.equal(new URL(page.url()).hash,'#respostas');
    const spoiler=page.locator('#respostas details.gabarito');
    const item=page.getByText('Que documento mostra a fraude?');
    assert.equal(await spoiler.locator('details').count(),20);
    assert(!await item.isVisible(), 'Question text must stay hidden until opt-in');
    const prompt=spoiler.locator(':scope > summary');
    await prompt.focus();
    await page.keyboard.press('Tab');
    assert(!await page.locator('#respostas .fold :focus').count(), 'Hidden question must not receive focus');
    await prompt.focus();await page.keyboard.press('Enter');
    await item.click();
    assert(await page.getByText('O testamento falso que estava na pasta.').isVisible());
    await a11y();
    await route('comandos/');await theme('.searchline','.crumb a','color');
    await page.getByRole('searchbox').fill('galpao de jardinagem');
    assert(await page.locator('#c2-03 code',{hasText:'olhar galpão de jardinagem'}).isVisible());await fit();
    const search=page.getByRole('searchbox');
    await search.fill('zzzzsemresultado');assert(await page.getByText('Não encontrei esse comando.',{exact:false}).isVisible());
    await page.keyboard.press('Escape');assert.equal(await search.inputValue(),'');assert.equal(await page.locator('details[open]').count(),0);
    await page.locator('summary').first().click();await a11y();await fit();
    await search.fill('cavar com pazinha');
    const mine=page.locator('#c6-05');
    assert(await mine.getByText('cavar com pazinha',{exact:true}).isVisible());
    assert.equal(await mine.locator('code').count(),1);
    assert.equal(await mine.locator('code').getAttribute('lang'),'pt-BR');
    await a11y();await fit();
    if(shots&&(width===1280||width===390))await page.screenshot({path:path.join(shots,'comandos-'+width+'.png')});
    await search.fill('examine liquid');
    const liquid=page.locator('#c5-06');
    assert(await liquid.getByRole('heading',{name:'Examinar o líquido'}).isVisible());
    assert.equal(await liquid.locator('code').getAttribute('lang'),'en');
    for(const [requested, actual] of [['examinar liquido','examine liquid'],['pegar botao','take button']]){
      await search.fill(requested);
      assert(await page.locator('code:visible').filter({hasText:actual}).isVisible());
      assert.equal(await page.locator('code:visible').filter({hasText:requested}).count(),0);
    }
    for(const missing of ['dig with trowel','observar aves','testamento falso']){
      await search.fill(missing);
      assert.equal(await page.locator('.command:visible').count(),0, 'Should not expose '+missing);
      assert(await page.getByText('Não encontrei esse comando.',{exact:false}).isVisible());
    }
    await search.fill('pular');
    assert(await page.locator('#c7-03').getByText('pular',{exact:true}).isVisible());
    await search.fill('passar');
    assert(await page.locator('#c7-04 code').isVisible());
    await route('comandos/#c6-05');
    await page.locator('#c6-05 code').waitFor({state:'visible'});
    assert.equal(await search.inputValue(),'');
    await route('capitulo-6/#entrada');
    const entrance=page.locator('#entrada');
    const solution=entrance.locator('.steps');
    assert(!await solution.isVisible());
    await entrance.getByText('Outra pista',{exact:true}).click();
    assert(!await solution.isVisible());
    await entrance.getByText('Ver o passo a passo',{exact:true}).click();
    assert(await solution.isVisible());
    if(shots&&width===390)await page.screenshot({path:path.join(shots,'pistas-390.png')});
    for(const extra of ['fontes/','evidencias/']){await route(extra);await fit();}
    await ctx.close();console.log('Chromium '+width+'px: routes, keyboard, spoilers, filters, YuTheme, reduced motion, accessibility passed');
  }
  await verifyStarfield(browser,url,folder,shots);
  const nojs=await browser.newContext({javaScriptEnabled:false});
  const p=await nojs.newPage();await p.goto(url+'capitulo-2/');
  const first=p.locator('.goal').first();
  assert(!await first.locator('.steps').isVisible());
  await first.getByText('Uma pista',{exact:true}).click();
  assert(await first.locator('details').first().locator('.fold').isVisible());
  assert(!await first.locator('.steps').isVisible());
  await first.getByText('Ver o passo a passo',{exact:true}).click();assert(await first.locator('.steps').isVisible());
  await p.goto(url+'capitulo-7/#respostas');
  const spoiler=p.locator('#respostas details.gabarito');
  const question=p.getByText('Que documento mostra a fraude?');
  assert(!await question.isVisible(), 'Direct link must not reveal spoilers without JS');
  await spoiler.locator(':scope > summary').click();
  await question.click();
  assert(await p.getByText('O testamento falso que estava na pasta.').isVisible());
  await p.goto(url);assert.equal(await p.locator('.chaplist a').count(),7);
  assert.equal(await p.locator('#fundo-estrelado canvas').count(),0);await nojs.close();
  assert.deepEqual(errors,[]);
}finally{
  if(browser)await browser.close();
  await new Promise(resolve=>server.close(resolve));
}
