import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import path from 'node:path';
import {stripTypeScriptTypes} from 'node:module';

const canvasSelector='#fundo-estrelado > canvas';

async function controlFrames(page){
  await page.addInitScript(()=>{
    const nativeFrame=window.requestAnimationFrame.bind(window);
    let seed=6798123;
    Math.random=()=>((seed=(seed*48271)%2147483647)/2147483647);
    let next=1;const queue=new Map();
    window.requestAnimationFrame=fn=>{const id=next++;queue.set(id,fn);return id;};
    window.cancelAnimationFrame=id=>queue.delete(id);
    window.guideTestFrames={
      step(frames){
        for(let i=0;i<frames;i++){
          const work=[...queue.entries()];
          for(const [id,fn] of work){if(queue.delete(id))fn(i*(1000/60));}
        }
      },
      pending:()=>queue.size,
      settle:()=>new Promise(resolve=>nativeFrame(()=>nativeFrame(resolve)))
    };
  });
}

async function sample(page,frames=0){
  return page.locator(canvasSelector).evaluate((canvas,{frames})=>{
    window.guideTestFrames.step(frames);
    return {
      pixels:canvas.toDataURL(),
      width:canvas.width,height:canvas.height,frames:window.guideTestFrames.pending()
    };
  },{frames});
}

async function paintProof(page){
  const area=await page.screenshot({clip:{x:0,y:0,width:17,height:Math.min(650,await page.evaluate(()=>innerHeight))},scale:'css'});
  // That strip is outside the text column and art. Compare actual composited
  // screenshots to catch correct canvas pixels hidden behind a solid body.
  await page.addStyleTag({content:'#fundo-estrelado{visibility:hidden}'});
  const without=await page.screenshot({clip:{x:0,y:0,width:17,height:Math.min(650,await page.evaluate(()=>innerHeight))},scale:'css'});
  assert(!area.equals(without),'starfield is mounted but not visible behind the page');
}

export async function verifyStarfield(browser,url,folder,shots){
  const lock=JSON.parse(await readFile(new URL('../data/theme-lock.json',import.meta.url),'utf8'));
  const src='src/effects/starfield-depth.ts';
  const source=await readFile(path.join(folder,'yutheme',src),'utf8');
  assert.equal(createHash('sha256').update(source).digest('hex'),lock.files[src]);
  // Node's built-in type stripping is independent of the tsc build. This
  // byte-locked upstream source is our reference, not a second drawing engine.
  const reference=stripTypeScriptTypes(source,{mode:'strip'});
  for(const [width,height,dpr] of [[1280,850,1],[390,844,3]]){
    const ctx=await browser.newContext({viewport:{width,height},deviceScaleFactor:dpr,reducedMotion:'no-preference'});
    try{
      const page=await ctx.newPage(),original=await ctx.newPage();
      await controlFrames(page);await controlFrames(original);
      await original.route('**/assets/estrelas.js',route=>route.fulfill({
        contentType:'application/javascript',
        body:reference+'\nmountStarfieldDepth(document.querySelector("#fundo-estrelado"));\n'
      }));
      for(const p of [page,original]){await p.goto(url);await p.locator(canvasSelector).waitFor();await p.evaluate(()=>window.guideTestFrames.settle());}
      const count=await page.locator(canvasSelector).count();assert.equal(count,1);
      assert.equal(await page.locator('#fundo-estrelado').getAttribute('aria-hidden'),'true');
      assert.equal(await page.locator(canvasSelector).evaluate(c=>getComputedStyle(c).pointerEvents),'none');
      await page.getByRole('link',{name:'Começar pelo capítulo 1'}).click({trial:true});
      const initial=await sample(page,1);
      assert.equal(initial.width,width*Math.min(dpr,2));assert.equal(initial.height,height*Math.min(dpr,2));
      assert.equal(initial.frames,1);
      assert.deepEqual(initial,await sample(original,1),'First comparable raster differs from upstream');
      const moving=await sample(page,12);
      assert.notEqual(initial.pixels,moving.pixels,'Stars are not animated');
      assert.deepEqual(moving,await sample(original,12),'Frame travel or trails differ from upstream');
      if(shots){await page.mouse.move(0,0);await page.evaluate(()=>document.fonts.ready);await page.screenshot({path:path.join(shots,'estrelas-'+width+'.png'),fullPage:false,scale:'css'});}
      for(const p of [page,original]){await p.emulateMedia({reducedMotion:'reduce'});await p.evaluate(()=>window.guideTestFrames.settle());}
      const reduced=await sample(page);
      assert.equal(reduced.frames,0);assert.deepEqual(reduced,await sample(page,12));
      assert.deepEqual(reduced,await sample(original,12),'Reduced-motion raster differs from upstream');
      for(const p of [page,original]){await p.setViewportSize({width:width-20,height:height-20});await p.evaluate(()=>window.guideTestFrames.settle());}
      const resized=await sample(page);
      assert.equal(resized.width,(width-20)*Math.min(dpr,2));
      assert.equal(resized.height,(height-20)*Math.min(dpr,2));
      assert.deepEqual(resized,await sample(original),'Resize raster differs from upstream');
      await paintProof(page);
      await page.goto(url+'capitulo-1/');
      await page.locator(canvasSelector).waitFor();
      const fold=page.locator('.goal details').first();
      await fold.locator('summary').click();
      assert(await fold.locator('.fold').isVisible());
      const contrast=await fold.evaluate(node=>{
        const luminance=color=>{
          const channels=color.match(/\d+(?:\.\d+)?/g).slice(0,3).map(v=>{
            const c=Number(v)/255;return c<=0.04045?c/12.92:((c+0.055)/1.055)**2.4;
          });
          return channels[0]*0.2126+channels[1]*0.7152+channels[2]*0.0722;
        };
        const bg=getComputedStyle(node).backgroundColor;
        const contrast=text=>(luminance(text)+.05)/(luminance(bg)+.05);
        return {background:bg,summary:contrast(getComputedStyle(node.querySelector('summary')).color),
          reading:contrast(getComputedStyle(node.querySelector('.fold')).color)};
      });
      assert.match(contrast.background,/^rgb\(/,'reading panel is not opaque');
      assert(contrast.summary>=4.5&&contrast.reading>=4.5,'reading contrast: '+JSON.stringify(contrast));

      console.log('Starfield '+width+'px (DPR '+dpr+'): pixel parity with upstream, motion/resize, visible stacking, input and reading contrast passed');
    } finally { await ctx.close(); }
  }
}
