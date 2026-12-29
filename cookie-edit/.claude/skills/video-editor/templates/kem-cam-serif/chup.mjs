// Chụp lớp chữ/đồ hoạ trong suốt theo từng khung. node chup.mjs <file.html> <f0> <f1> -> stdout: [u32 frame][u32 len][png]
import {spawn} from 'child_process';import {mkdtempSync,rmSync} from 'fs';import {tmpdir} from 'os';import {join} from 'path';
const [,,html,f0,f1]=process.argv;const dir=mkdtempSync(join(tmpdir(),'kc-'));
const ch=spawn('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',['--headless=new','--remote-debugging-port=0',`--user-data-dir=${dir}`,'--hide-scrollbars','--allow-file-access-from-files','--no-first-run','--disk-cache-size=1','about:blank'],{stdio:['ignore','ignore','pipe']});
const url=await new Promise(r=>{let b='';ch.stderr.on('data',d=>{b+=d;const m=b.match(/ws:\/\/\S+/);if(m)r(m[0])})});
const port=url.match(/:(\d+)\//)[1];const tg=(await(await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t=>t.type=='page');
const ws=new WebSocket(tg.webSocketDebuggerUrl);await new Promise(r=>ws.onopen=r);let id=0;const P=new Map();
ws.onmessage=e=>{const m=JSON.parse(e.data);if(m.id){P.get(m.id)(m.result||m);P.delete(m.id)}};
const S=(method,params={})=>new Promise(r=>{P.set(++id,r);ws.send(JSON.stringify({id,method,params}))});
const ev=async x=>{const r=await S('Runtime.evaluate',{expression:x,awaitPromise:true,returnByValue:true});if(r.exceptionDetails)throw Error(JSON.stringify(r.exceptionDetails));return r.result?.value};
await S('Emulation.setDeviceMetricsOverride',{width:1080,height:1920,deviceScaleFactor:1,mobile:false});
await S('Emulation.setDefaultBackgroundColorOverride',{color:{r:0,g:0,b:0,a:0}});
let ok=false;
for(let k=0;k<5&&!ok;k++){await S('Page.navigate',{url:'file://'+encodeURI(html)});for(let i=0;i<60&&!ok;i++){await new Promise(r=>setTimeout(r,150));ok=await ev('window.ready===true')}}
if(!ok){console.error('page not ready (font?)');ch.kill();rmSync(dir,{recursive:true,force:true});process.exit(1)}
const FR=f1?Array.from({length:f1-f0},(_,i)=>+f0+i):f0.split(',').map(Number);
const out=b=>new Promise(r=>process.stdout.write(b)?r():process.stdout.once('drain',r));
let last=null;
for(const f of FR){const s=await ev(`seek(${f}/30)`);if(f1&&s===last)continue;last=s;
 const r=await S('Page.captureScreenshot',{format:'png',optimizeForSpeed:true});const b=Buffer.from(r.data,'base64');const h=Buffer.alloc(8);h.writeUInt32LE(f,0);h.writeUInt32LE(b.length,4);await out(h);await out(b)}
ws.close();ch.kill();await new Promise(r=>ch.on('exit',r));try{rmSync(dir,{recursive:true,force:true})}catch{}
process.exit(0);
