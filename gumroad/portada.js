// node portada.js ficha.json obra.png carpeta-de-salida
// Genera portada.png (2560×1440) y miniatura.png (1200×1200) según la guía Línea visual Arteknov.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),{pathToFileURL}=require('url');
(async()=>{const [ficha,obra,dir]=process.argv.slice(2);if(!dir)throw Error('Uso: node portada.js ficha.json obra.png carpeta');
 const f=JSON.parse(fs.readFileSync(ficha)),q=f.portada;fs.mkdirSync(dir,{recursive:true});
 const b=await chromium.launch();try{for(const [n,w,h] of[['portada',1280,720],['miniatura',600,600]]){
  const p=await b.newPage({viewport:{width:w,height:h},deviceScaleFactor:2});await p.goto(pathToFileURL(path.join(__dirname,'portada.html')).href);
  const r=await p.evaluate(async({q,src,mini})=>{document.body.classList.toggle('mini',mini);const i=new Image();i.src=src;await i.decode();
   const o=document.getElementById('obra');o.style.backgroundImage=`url("${src}")`;o.style.backgroundPosition=q.encuadre||'50% 50%';
   const h1=document.querySelector('h1'),d=document.querySelector('p');h1.textContent=q.titulo;d.textContent=q.linea;await document.fonts.ready;await document.getElementById('logo').decode();
   const lineas=e=>{const g=document.createRange();g.selectNodeContents(e);return new Set([...g.getClientRects()].map(r=>Math.round(r.top))).size};
   return{ancho:i.naturalWidth,lineas:lineas(h1),dato:mini?1:lineas(d),tope:document.getElementById('t').getBoundingClientRect().top/innerHeight,desborda:h1.scrollWidth>h1.clientWidth+1}
  },{q,src:pathToFileURL(path.resolve(obra)).href,mini:n==='miniatura'});
  if(r.lineas>2||r.dato>1||r.desborda||r.tope<.7)throw Error(`${n}: el texto no cabe en el 30 % inferior; acorta el título o la línea`);
  if(r.ancho<w*2)console.warn(`${n}: la obra mide ${r.ancho} px de ancho; usa una de al menos ${w*2} px para que salga nítida`);
  await p.screenshot({path:path.join(dir,n+'.png')});await p.close()}}finally{await b.close()}})().catch(e=>{console.error(e.message);process.exit(1)});
