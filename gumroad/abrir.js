// node abrir.js carpeta pagina.html ...  Abre cada página desde el disco, sin red, y devuelve sus errores en JSON.
const {chromium}=require('playwright'),path=require('path'),{pathToFileURL}=require('url');
(async()=>{const [raiz,...paginas]=process.argv.slice(2),out=[];
 const b=await chromium.launch({args:['--use-angle=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist','--use-fake-device-for-media-stream']});
 for(const pagina of paginas){const c=await b.newContext({viewport:{width:1280,height:720}}),p=await c.newPage(),e=new Set();
  await c.route(/^(https?|wss?):/,r=>{e.add('pide internet: '+r.request().url().slice(0,90));r.abort()});
  p.on('pageerror',x=>e.add(String(x).slice(0,160)));
  p.on('console',m=>m.type()==='error'&&!/ERR_FAILED|ERR_FILE_NOT_FOUND/.test(m.text())&&e.add(m.text().slice(0,160)));
  p.on('requestfailed',r=>r.url().startsWith('file:')&&e.add('no encuentra '+path.basename(decodeURI(r.url()))));
  try{await p.goto(pathToFileURL(path.join(raiz,pagina)).href,{timeout:30000});await p.waitForTimeout(1500)}catch(x){e.add(String(x).split('\n')[0].slice(0,160))}
  out.push({pagina,errores:[...e]});await c.close()}
 await b.close();console.log(JSON.stringify(out))})().catch(e=>{console.error(e);process.exit(1)});
