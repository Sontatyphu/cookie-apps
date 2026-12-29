"""Phong cách KEM - CAM - SERIF (anh Sơn duyệt 22/12/2026): xen kẽ toàn mặt (chữ Playfair trắng/vàng) và nền kem (Newsreader + cam).
Dùng: from kem import *; dung('jobs/x', [face(...), cream(...)], preview=[giây,...] hoặc None)"""
import subprocess,struct,re,json,sys,os,wave,base64
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, cv2
T=Path(__file__).resolve().parent; ROOT=T.parents[4]; BIN=T.parents[1]/'.runtime/bin'; FF=str(BIN/'ffmpeg')
sys.path.insert(0,str(T.parents[1]/'scripts')); from lam_min import lam_min
MIN=35   # làm mịn da mặc định, tương đương CapCut 35% (anh Sơn chốt 22/12/2026); 0 = tắt
MAU=None # chỉnh màu của app: dict muc,sg,tp,bh,am,hg,vs,vt,at (-100..100). Công thức phải y hệt mauTinh() trong app/index.html
W,H,FPS=1080,1920,30
def mau_bang(m):
    sg,tp,bh,am,hg,vs,vt,at=[float(m.get(k,0))/100 for k in('sg','tp','bh','am','hg','vs','vt','at')]
    g=np.array([1+.25*am+.08*hg,1-.12*hg,1-.25*am+.08*hg]); M=((1+bh)*np.eye(3)-bh*np.array([.2126,.7152,.0722]))*g
    y=(np.arange(256)/255.)[:,None]**(2**-sg)
    y=np.clip(y+tp*1.6*y*(1-y)*(2*y-1)+vs*.35*y**3+vt*(1-y)**3*(.12+1.2*y)+at*np.array([.8,0,-.8])*y*(1-y)**3,0,1)
    return M[::-1,::-1].copy(),np.rint(y[:,::-1]*255).astype(np.uint8).reshape(256,1,3)   # khung hình là BGR
def to_mau(v,m,b=None):
    k=float((m or {}).get('muc',0))/100
    if k<=0: return v
    M,L=b or mau_bang(m); return cv2.addWeighted(v,1-k,cv2.LUT(cv2.transform(v,M),L),k,0)
def logo(n,px,col): 
    s=(T/f'{n}.svg').read_text(); return f'<span style="display:inline-block;width:{px}px;height:{px}px;line-height:0">'+s.replace('<svg',f'<svg width="{px}" height="{px}" fill="{col}"',1)+'</span>'
CLAUDE=lambda px:logo('claude',px,'#D97757'); OPENAI=lambda px:logo('openai',px,'#1f1a16')
CHECK='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>'
CROSS='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>'
PERSON='<svg viewBox="0 0 40 48"><circle cx="20" cy="13" r="10"/><path d="M2 48c0-13 8-20 18-20s18 7 18 20z"/></svg>'
CURSOR='<svg width="76" height="76" viewBox="0 0 24 24"><path d="M5 2l14 11-6.5.8L9 20z" fill="#1f1a16" stroke="#fff" stroke-width="1.4"/></svg>'
CSS='''@font-face{font-family:BV;font-weight:500;src:url(BeVietnamPro-Medium.ttf)}@font-face{font-family:BV;font-weight:600;src:url(BeVietnamPro-SemiBold.ttf)}@font-face{font-family:BV;font-weight:800;src:url(BeVietnamPro-ExtraBold.ttf)}
*{box-sizing:border-box;margin:0;font-variant-numeric:lining-nums}html,body{background:transparent}body{width:1080px;height:1920px;position:relative;overflow:hidden;font-family:BV;color:#1f1a16}
.sc{position:absolute;inset:0;display:none}.abs{position:absolute}[data-in]{will-change:transform,opacity}
.brand{position:absolute;right:56px;top:60px;font:800 22px BV;letter-spacing:4px}.slo{position:absolute;left:56px;bottom:44px;font:600 19px BV;letter-spacing:1.5px}
.face .sh{position:absolute;inset:0;background:linear-gradient(#0009,#0003 20%,#0000 30%,#0000 78%,#0009)}.face .brand,.face .slo,.tin .brand,.tin .slo{color:#fffc;text-shadow:0 2px 8px #000a}
.hd{position:absolute;left:60px;right:60px;top:114px;text-align:center;font-family:"Playfair Display";color:#fff;line-height:1.16}
.hd .ln{display:block;white-space:nowrap;width:max-content;margin:0 auto;transform-origin:50% 50%}.w{display:inline-block;white-space:pre}
.hd .b,.hd .y,.hd .r{font-weight:800;font-size:80px;text-shadow:0 4px 22px #000c}.hd .Y{font-weight:800;font-size:116px;line-height:1.05;color:#FFC22E;text-shadow:0 0 34px #ff8a0077,0 4px 18px #000c}.hd .i{font-weight:500;font-style:italic;font-size:46px;text-shadow:0 3px 14px #000d}
.hd .y{color:#FFC22E;text-shadow:0 0 34px #ff8a0077,0 4px 18px #000c}.hd .r{color:#FF5A3C;text-shadow:0 4px 18px #000c}
.pillw{position:absolute;left:0;right:0;bottom:150px;text-align:center}.pill{display:inline-block;background:#F26A1B;color:#fff;font:800 38px BV;padding:24px 46px;border-radius:99px;box-shadow:0 14px 44px #0008}
.cream .brand{color:#1f1a1699}.cream .slo{color:#1f1a1688}.k{position:absolute;left:64px;top:140px;font:800 27px BV;letter-spacing:3.5px;color:#E0560B}
.t{position:absolute;left:60px;top:182px;font:600 92px/1.16 Newsreader;letter-spacing:-1.5px}.t .ln{display:block;width:max-content;white-space:nowrap;transform-origin:0 60%;position:relative}
.t .em{font-style:italic;color:#E0560B}.t .hl{position:absolute;left:0;right:-6px;top:62%;height:30%;background:#FFD27A;transform-origin:0 50%;z-index:-1}.t{z-index:0}
.cap{position:absolute;left:40px;right:40px;top:1168px;text-align:center;font:800 44px BV;letter-spacing:-1px;display:none}.cap .o{color:#E0560B}
.card{background:#fffdf9;border-radius:26px;box-shadow:0 14px 40px #6b482018;position:absolute;left:60px;right:60px}
.row{display:flex;align-items:center;gap:30px;padding:0 38px}.no{font:italic 600 62px Newsreader;color:#E0560B;width:74px}.h{font:600 50px/1.15 Newsreader;white-space:nowrap}.s{font:500 27px BV;color:#7d7369;margin-top:4px}
.x2{margin-left:auto;font:800 50px BV;color:#fff;background:#F26A1B;border-radius:18px;padding:8px 24px}.ck{margin-left:auto;width:56px;height:56px;border-radius:50%;background:#F26A1B;color:#fff;padding:11px;flex:none}
.bub{position:absolute;max-width:780px;padding:30px 38px;font:600 38px/1.35 BV;border-radius:34px;box-shadow:0 14px 40px #6b482018}.chip{display:inline-block;background:#fffdf9;border-radius:99px;padding:16px 30px;font:800 32px BV;box-shadow:0 8px 24px #6b482018}'''
JS='''const C=(x)=>Math.min(1,Math.max(0,x)),E=x=>1-Math.pow(1-x,3),B=x=>{const c=1.9;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
const SC=[...document.querySelectorAll('.sc')].map(e=>({e,a:+e.dataset.a,b:+e.dataset.b,it:[...e.querySelectorAll('[data-in]')],cp:[...e.querySelectorAll('.cap')]}));
function seek(t){t/=window.NHIP||1;let sig='';for(const s of SC){const on=t>=s.a-1e-4&&t<s.b-1e-4;s.e.style.display=on?'block':'none';if(!on)continue;sig+=s.a+'|';
 for(const c of s.cp){const v=t>=+c.dataset.a&&t<+c.dataset.b;c.style.display=v?'block':'none';if(v)sig+='c'+c.dataset.a}
 for(const e of s.it){const f=e.dataset.fx||'up',d=+(e.dataset.d||({w:.26,up:.42,pop:.4,left:.42,right:.42,hl:.4,spin:1.1,grow:.8}[f]||.4)),p=C((t-e.dataset.in)/d);sig+=p.toFixed(3)+',';
  const q=E(p),o=C(p*1.6);let tr='',fl='';
  if(f=='w'){tr=`translateY(${(1-q)*14}px)`;fl=p<1?`blur(${((1-q)*9).toFixed(2)}px)`:''}
  else if(f=='up')tr=`translateY(${(1-q)*54}px)`;else if(f=='left')tr=`translateX(${(1-q)*-120}px)`;else if(f=='right')tr=`translateX(${(1-q)*120}px)`;
  else if(f=='pop')tr=`scale(${.55+.45*B(p)})`;else if(f=='hl')tr=`scaleX(${q})`;else if(f=='spin')tr=`rotate(${(1-q)*-300}deg)`;else if(f=='grow')tr=`scaleY(${q})`;
  else if(f=='path'){const P=e.dataset.path.split(';').map(x=>x.split(',').map(Number));let x=P[0][1],y=P[0][2];for(let i=1;i<P.length;i++){const u=E(C((t-P[i][0]+.6)/.6));x+=(P[i][1]-P[i-1][1])*u;y+=(P[i][2]-P[i-1][2])*u}tr=`translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`;sig+=x.toFixed(1)}
  e.style.opacity=f=='grow'||f=='hl'?1:o;e.style.transform=tr;e.style.filter=fl}}return sig}
document.fonts.ready.then(async()=>{for(const f of ['800 80px "Playfair Display"','italic 500 46px "Playfair Display"','600 92px Newsreader','italic 600 92px Newsreader','800 44px BV','600 38px BV','500 27px BV'])await document.fonts.load(f,'ệữẵđ20');await Promise.all([...document.images].map(i=>i.decode()));
 for(const s of SC){s.e.style.display='block';for(const l of s.e.querySelectorAll('.ln')){const m=+l.dataset.max;if(l.offsetWidth>m){l.style.fontSize=parseFloat(getComputedStyle(l).fontSize)*m/l.offsetWidth+'px'}}
  for(const c of s.cp){c.style.display='block';c.style.whiteSpace='nowrap';let z=44;while(c.scrollWidth>1000&&z>28)c.style.fontSize=--z+'px';c.style.display='none'}s.e.style.display='none'}
 window.fontsok=['800 80px "Playfair Display"','600 92px Newsreader'].every(f=>document.fonts.check(f));window.ready=window.fontsok});'''
def words(txt,t0,t1,cls=''):
    ws=txt.split(' '); n=len(ws); return ''.join(f'<span class="w {cls}" data-fx="w" data-in="{t0+(t1-t0)*i/max(n,1):.2f}">{w}{" " if i<n-1 else ""}</span>' for i,w in enumerate(ws))
def caps(cs,end):
    o=''
    for i,(t,x) in enumerate(cs):
        e=cs[i+1][0] if i+1<len(cs) else end; parts=[(p,j%2) for j,p in enumerate(x.split('*')) if p.strip()]
        ws=[(w,h) for p,h in parts for w in p.split()]; r=min((e-t)*.75,len(ws)*.17)
        o+=f'<div class="cap" data-a="{t}" data-b="{e}">'+' '.join(f'<span class="w {"o" if h else ""}" data-fx="w" data-d=".16" data-in="{t+r*k/len(ws):.2f}">{w}</span>' for k,(w,h) in enumerate(ws))+'</div>'
    return o
BR='<div class="brand">SOHA GROUP</div>'; SL='<div class="slo">TRẦN ANH SƠN - VÌ SỰ THÀNH CÔNG CỦA BẠN</div>'
def face(t,lines,pill=None):
    """lines=[(giây,'b|y|Y|r|i',chữ)]"""
    return dict(a=t,kind='face',sfx=[],html=lambda e:'<div class="sh"></div>'+BR+'<div class="hd">'+''.join(f'<span class="ln {c}" data-max="940">{words(x,s,s+min(.13*len(x.split()),.8))}</span>' for s,c,x in lines)+'</div>'+(f'<div class="pillw"><span class="pill" data-fx="pop" data-in="{pill[0]}">{pill[1]}</span></div>' if pill else '')+SL,pill=pill)
def tin(t,anh,t_in,crop=None,to=(),w=620,top=106):
    """Cảnh BÀI BÁO: ảnh chụp tin nửa trên, mặt hạ xuống nửa dưới (hợp lúc anh chỉ tay lên).
    crop=(x0,y0,x1,y1) theo pixel ảnh gốc; to=[(giây,x0,y0,x1,y1)] vệt tô vàng, cũng theo pixel ảnh gốc."""
    im=cv2.imread(str(ROOT/anh)); x0,y0,x1,y1=crop or (0,0,im.shape[1],im.shape[0]); im=im[y0:y1,x0:x1]; k=w/(x1-x0)
    b=base64.b64encode(cv2.imencode('.jpg',im,[1,95])[1].tobytes()).decode()
    hl=''.join(f'<i data-fx="hl" data-in="{a}" style="position:absolute;left:{(p-x0)*k:.0f}px;top:{(q-y0)*k:.0f}px;width:{(u-p)*k:.0f}px;height:{(z-q)*k:.0f}px;background:#FFD21F;mix-blend-mode:multiply;transform-origin:0 50%;border-radius:6px"></i>' for a,p,q,u,z in to)
    return dict(a=t,kind='tin',sfx=[t_in],html=lambda e:BR+f'<div class="abs" data-fx="pop" data-in="{t_in}" style="left:{(W-w)//2}px;top:{top}px;width:{w}px;height:{(y1-y0)*k:.0f}px;border-radius:26px;overflow:hidden;background:#fff;box-shadow:0 20px 60px #000b,0 0 0 5px #fff"><img src="data:image/jpeg;base64,{b}" style="width:100%;display:block">{hl}</div>'+SL)
def cream(t,k,t1,t2,body,cs):
    b,s=body
    def h(e):
        n=len(t1.split()); a=t+.12
        return BR+f'<div class="k" data-in="{t+.05}" data-fx="w">{k}</div><div class="t"><span class="ln" data-max="960">{words(t1,a,a+.1*n)}</span><span class="ln em" data-max="940"><i class="hl" data-fx="hl" data-in="{a+.1*n+.25:.2f}"></i>{words(t2,a+.1*n,a+.1*n+.4)}</span></div>'+b+caps(cs,e)+SL
    return dict(a=t,kind='cream',sfx=s,html=h)
# --- khối minh hoạ: trả (html, [giây có tiếng ting]) ---
def rows(items,num=True):
    n=len(items); h=190 if n<3 else 164; g=26; top=560 if n<3 else 530
    return ''.join(f'<div class="card row" data-fx="left" data-in="{t}" style="top:{top+i*(h+g)}px;height:{h}px">'+(f'<div class="no">0{i+1}</div>' if num else '')+f'<div><div class="h">{a}</div><div class="s">{b}</div></div>'+(f'<div class="ck" data-fx="pop" data-in="{t+.25:.2f}">{CHECK}</div>' if c is None else f'<div class="x2" data-fx="pop" data-in="{t+.25:.2f}">{c}</div>')+'</div>' for i,(t,a,b,c) in enumerate(items)),[i[0]+.1 for i in items]
def halves(l,r,extra=''):
    def one(x,left):
        t,good,h,ls=x; col='#E0560B' if good else '#D3321C'
        return f'<div class="card" data-fx="{"left" if left else "right"}" data-in="{t}" style="left:{60 if left else 555}px;right:auto;width:465px;top:530px;height:500px;padding:40px;background:{"#FFF3DC" if good else "#fffdf9"}"><div data-fx="pop" data-in="{t+.2:.2f}" style="width:84px;height:84px;border-radius:50%;background:{col};color:#fff;padding:18px">{CHECK if good else CROSS}</div><div class="h" style="font-size:62px;margin:26px 0 20px;color:{col}">{h}</div>'+''.join(f'<div style="font:600 33px/1.55 BV">{y}</div>' for y in ls)+'</div>'
    return one(l,1)+one(r,0)+extra,[l[0]+.1,r[0]+.1]
def chips(items):
    return ''.join(f'<div class="card row" data-fx="pop" data-in="{t}" style="left:{60+i%2*490}px;right:auto;width:470px;top:{530+i//2*180}px;height:154px;gap:22px;padding:0 30px"><div class="ck" style="margin:0">{CHECK}</div><div class="h" style="font-size:44px">{x}</div></div>' for i,(t,x) in enumerate(items)),[t for t,_ in items]
def people(ts,cols,left,right,sub,t2,h=470):
    return f'<div class="card" data-in="{ts[0]-.3:.2f}" style="top:530px;height:{h}px;padding:40px 44px"><div style="display:grid;grid-template-columns:repeat(10,1fr);gap:34px 22px">'+''.join(f'<div data-fx="pop" data-in="{t:.2f}" style="fill:{c}">{PERSON}</div>' for t,c in zip(ts,cols))+f'</div><div style="display:flex;justify-content:space-between;margin-top:42px;font:800 40px BV"><span style="color:#E0560B">{left}</span><span data-fx="w" data-in="{t2}" style="color:#A86400">{right}</span></div><div class="s" style="font-size:29px;margin-top:12px">{sub}</div></div>',[ts[0]]+([t2] if right else [])
def biglogo(t,svg,name,sub):
    return f'<svg class="abs" data-fx="spin" data-in="{t}" style="left:330px;top:500px" width="420" height="420" viewBox="0 0 420 420"><circle cx="210" cy="210" r="196" fill="none" stroke="#F26A1B" stroke-width="7" stroke-dasharray="26 22" stroke-linecap="round"/></svg><div class="abs" data-fx="pop" data-in="{t}" style="left:410px;top:580px;width:260px;height:260px;border-radius:60px;background:#fffdf9;display:flex;align-items:center;justify-content:center;box-shadow:0 18px 50px #6b482030">{svg}</div><div class="abs" data-in="{t+.2:.2f}" style="left:0;right:0;top:950px;text-align:center"><div class="h" style="font-size:72px">{name}</div><div class="s" style="font-size:32px">{sub}</div></div>',[t]
def window(t,title,inner,path):
    p=';'.join(f'{a},{b},{c}' for a,b,c in path)
    return f'<div class="card" data-in="{t}" style="top:530px;height:520px;overflow:hidden"><div style="height:74px;background:#f1e9dc;display:flex;align-items:center;gap:14px;padding:0 28px;font:600 27px BV;color:#7d7369">'+''.join(f'<i style="width:22px;height:22px;border-radius:50%;background:{c}"></i>' for c in('#D3321C','#FFB43A','#F26A1B'))+f'<span style="margin-left:14px">{title}</span></div>{inner}</div><div class="abs" style="left:0;top:0" data-fx="path" data-in="{path[0][0]}" data-path="{p}">{CURSOR}</div>',[t]
def desk(ts):
    n=['Email','Báo cáo','Bảng tính','Tài liệu','Trình duyệt','Thiết kế']
    return '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:26px;padding:34px">'+''.join(f'<div style="height:176px;border-radius:22px;background:#f6efe3;position:relative;display:flex;align-items:center;justify-content:center;font:800 32px BV">{x}<div class="abs" data-in="{t}" data-fx="w" style="inset:0;border-radius:22px;border:6px solid #F26A1B"></div></div>' for x,t in zip(n,ts))+'</div>'
def timeline(t):
    return f'<div style="padding:30px 34px"><div style="height:200px;border-radius:20px;background:#2a221c;display:flex;align-items:center;justify-content:center"><svg width="80" height="80" viewBox="0 0 24 24" fill="#FFC22E"><path d="M7 4l13 8-13 8z"/></svg></div><div style="display:flex;gap:10px;margin-top:26px">'+''.join(f'<div style="height:78px;width:{w}px;border-radius:14px;background:{c};position:relative">{x}</div>' for w,c,x in((210,'#FFD08A',''),(250,'#F6A65E',f'<div class="abs" data-fx="pop" data-in="{t}" style="inset:-8px;border:7px solid #D3321C;border-radius:18px"></div>'),(150,'#FFD08A',''),(250,'#F6A65E','')))+'</div><div style="height:40px;width:78%;border-radius:12px;background:#eadfcd;margin-top:16px"></div></div>'
def chat(ms):
    o='';y=530
    for t,me,x,h in ms:
        o+=f'<div class="bub" data-fx="{"right" if me else "left"}" data-in="{t}" style="top:{y}px;{"right:60px;background:#F26A1B;color:#fff;border-bottom-right-radius:8px" if me else "left:60px;background:#fffdf9;border-bottom-left-radius:8px;display:flex;align-items:center;gap:24px"}">{x}</div>'; y+=h
    return o,[m[0] for m in ms]
def double(t,svg,line,tl,tags=()):
    return f'<div class="card" data-in="{t}" style="top:530px;height:{330 if tags else 440}px;background:#FFF3DC;border:6px solid #F26A1B;padding:{34 if tags else 80}px 44px"><div style="display:flex;align-items:center;gap:44px">{svg}<div data-fx="pop" data-in="{t+.2:.2f}" style="font:800 150px/1 BV;color:#E0560B">×2</div><div class="h" style="font-size:52px;line-height:1.1;white-space:normal">Hạn mức<br>sử dụng</div></div><div data-in="{tl}" style="font:800 38px BV;margin-top:34px">{line}</div></div><div class="abs" style="left:50px;right:50px;top:896px;display:flex;flex-wrap:wrap;gap:18px;justify-content:center">'+''.join(f'<span class="chip" data-fx="pop" data-in="{a}">{x}</span>' for a,x in tags)+'</div>',[t+.2]+[a for a,_ in tags]
def loop(t,mid,tags):
    P=[(80,560),(690,560),(80,960),(690,960)]
    return f'<svg class="abs" data-fx="spin" data-in="{t}" style="left:330px;top:570px" width="420" height="420" viewBox="0 0 420 420"><g fill="none" stroke="#F26A1B" stroke-width="13" stroke-linecap="round"><path d="M40 190A172 172 0 0 1 350 110"/><path d="M380 230A172 172 0 0 1 70 310"/></g><path d="M372 142l-62-14 44-46z" fill="#F26A1B"/><path d="M48 278l62 14-44 46z" fill="#F26A1B"/></svg><div class="abs" data-fx="pop" data-in="{t+.2:.2f}" style="left:0;right:0;top:742px;text-align:center;font:800 44px/1.2 BV;color:#D3321C">{mid}</div>'+''.join(f'<span class="chip abs" data-fx="pop" data-in="{a}" style="left:{x}px;top:{y}px">{s}</span>' for (a,s),(x,y) in zip(tags,P)),[t]+[a for a,_ in tags]
def bars(t1,l1,t2,l2):
    return ''.join(f'<div class="abs" data-fx="grow" data-in="{t}" style="left:{x}px;bottom:{1920-1000}px;width:260px;height:{h}px;background:{c};border-radius:26px 26px 0 0;transform-origin:50% 100%"></div><div class="abs" data-in="{t}" style="left:{x}px;width:260px;top:1016px;text-align:center;font:800 54px BV;color:#1f1a16">{l}</div>' for t,l,x,h,c in((t1,l1,210,150,'#FFC65C'),(t2,l2,610,440,'linear-gradient(#D3321C,#F26A1B)'))),[t1,t2]
# --- dựng ---
def bg():
    y,x=np.mgrid[0:H,0:W].astype(np.float32); d=np.clip(np.hypot((x-W/2)/W,(y-H*.35)/H)/.85,0,1)[...,None]
    return (np.array([235,244,248],np.float32)*(1-d)+np.array([220,233,239],np.float32)*d).astype(np.uint8)
BG=bg(); PX,PY,PW,PH=270,1262,540,576
def rr(w,h,r):
    m=np.zeros((h*2,w*2),np.uint8); r*=2; cv2.rectangle(m,(r,0),(w*2-r-1,h*2-1),255,-1); cv2.rectangle(m,(0,r),(w*2-1,h*2-r-1),255,-1)
    for a,b in((r,r),(w*2-r-1,r),(r,h*2-r-1),(w*2-r-1,h*2-r-1)): cv2.circle(m,(a,b),r,255,-1)
    return cv2.resize(m,(w,h),interpolation=cv2.INTER_AREA)
RM=(rr(PW,PH,34)/255.).astype(np.float32)[...,None]
def shadow():
    m=np.zeros((H,W),np.float32); m[PY+18:PY+PH+18,PX:PX+PW]=.28; return cv2.GaussianBlur(m,(0,0),26)[...,None]
SHBG=(BG*(1-shadow())+np.array([16,45,74],np.float32)*shadow()).astype(np.uint8)
def L_face(v,z):
    c=np.empty_like(v); c[270:]=v[:H-270]; c[:270]=cv2.resize(v[:59][::-1],(W,270),interpolation=cv2.INTER_CUBIC)
    if z>1.0005: c=cv2.warpAffine(c,np.float32([[z,0,540*(1-z)],[0,z,960*(1-z)]]),(W,H),flags=cv2.INTER_LINEAR)
    return c
TIN=790   # hạ mặt xuống bao nhiêu px trong cảnh bài báo
def L_tin(v):
    c=np.empty_like(v); c[TIN:]=v[:H-TIN]; t=cv2.resize(v[:59][::-1],(W,TIN),interpolation=cv2.INTER_CUBIC)
    g=np.linspace(.45,1,TIN,dtype=np.float32)[:,None,None]; c[:TIN]=(t*g).astype(np.uint8); return c
def L_cream(v,p=1):
    dy=int((1-p)*420); o=(SHBG if dy==0 else BG).copy(); y=PY+dy; h=min(PH,H-y)
    pip=cv2.resize(v[64:64+1152],(PW,PH),interpolation=cv2.INTER_AREA)[:h]
    r=o[y:y+h,PX:PX+PW]; o[y:y+h,PX:PX+PW]=(pip*RM[:h]+r*(1-RM[:h])).astype(np.uint8); return o
ez=lambda x:1-(1-min(1,max(0,x)))**3
def base(S,i,v,t):
    s=S[i]; dt=t-s['a']; pk=S[i-1]['kind'] if i else s['kind']
    L=lambda k,zz=1.0:L_face(v,zz) if k=='face' else L_tin(v) if k=='tin' else L_cream(v)
    if s['kind']=='face': o=L_face(v,1+.035*min(1,dt/5) if i%2==0 else 1.035-.035*min(1,dt/5))
    elif s['kind']=='tin': o=L_tin(v)
    else: o=L_cream(v,ez(dt/.4) if pk!='cream' else 1)
    if pk!=s['kind'] and dt<.3:
        q=dt/.3; prev=cv2.GaussianBlur(cv2.resize(L(pk),(270,480)),(0,0),1+7*q); prev=cv2.resize(prev,(W,H)); prev=cv2.addWeighted(prev,1-.55*q,BG,.55*q,0); o=cv2.addWeighted(prev,1-ez(q),o,ez(q),0)
    return o
def over(o,ov):
    b,a=ov
    return cv2.add(cv2.multiply(o,a,scale=1/255.),b)
def dec(png):
    im=cv2.imdecode(np.frombuffer(png,np.uint8),cv2.IMREAD_UNCHANGED); a=im[...,3:]; return cv2.multiply(im[...,:3],cv2.merge([a]*3),scale=1/255.),255-cv2.merge([a]*3)
def page(job,S,end,nhip=1,them=''):
    for i,s in enumerate(S): s['b']=S[i+1]['a'] if i+1<len(S) else end+9
    f=T/f'_{Path(job).name}{"-app" if them else ""}.html'   # nằm cạnh font
    f.write_text(trang(S,end,nhip,them)); return f
def trang(S,end,nhip=1,them=''):
    for i,s in enumerate(S): s['b']=S[i+1]['a'] if i+1<len(S) else end+9
    return ('<!doctype html><meta charset=utf-8><link href="https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,800;1,500&family=Newsreader:ital,opsz,wght@0,6..72,600;1,6..72,600&display=block" rel="stylesheet"><style>'+CSS+'</style><body>'+''.join(f'<div class="sc {s["kind"]}" data-a="{s["a"]}" data-b="{s["b"]}">{s["html"](min(s["b"],end+9))}</div>' for s in S)+them+f'<script>window.NHIP={nhip};{JS}</script>')
def ovs(html,f0,f1):
    p=subprocess.Popen([str(BIN/'node'),str(T/'chup.mjs'),str(html),str(f0)]+([str(f1)] if f1 is not None else []),stdout=subprocess.PIPE)
    n=0
    while True:
        h=p.stdout.read(8)
        if len(h)<8: break
        f,l=struct.unpack('<II',h); yield f,dec(p.stdout.read(l)); n+=1
    if p.wait() or not n: raise RuntimeError('chup.mjs lỗi')
def rd(src,f0,n):
    m=MAU; tb=mau_bang(m) if m else None
    p=subprocess.Popen([FF,'-v','error','-ss',f'{f0/FPS:.4f}','-i',str(src),'-frames:v',str(n),'-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE)
    while True:
        b=p.stdout.read(W*H*3)
        if len(b)<W*H*3: break
        yield to_mau(lam_min(np.frombuffer(b,np.uint8).reshape(H,W,3),MIN),m,tb)
    p.wait()
def idx(S,t): return max(i for i,s in enumerate(S) if s['a']<=t+1e-4)
def dung(job,S,preview=None,workers=3,nhip=1.0,src=None,ra=None,them='',giong=0,nhac=None,tien=None):
    """nhip: hệ số kéo mốc giờ của S sang tight.mp4 (1.0 khi mốc giờ lấy thẳng từ tight.mp4)."""
    # src, ra, them, giong (dB), nhac=(file,mức), tien(hàm báo số khung): app edit dùng, canh.py không cần
    job=(ROOT/job).resolve(); src=Path(src or job/'public/raw/tight.mp4'); ra=Path(ra or job/'out/final.mp4')
    nf=int(subprocess.check_output([str(BIN/'ffprobe'),'-v','error','-select_streams','v:0','-count_packets','-show_entries','stream=nb_read_packets','-of','csv=p=0',str(src)]).decode().strip().strip(',')); end=nf/FPS/nhip; TAIL=36
    html=page(job,S,end,nhip,them)
    try:
        if preview is not None:
            P=[]
            fs=[int(t*nhip*FPS) for t in (preview or [min(s['b'],end)-.12 for s in S])]
            for f,ov in ovs(html,','.join(map(str,fs)),None):
                v=next(rd(src,min(f,nf-1),1)); P.append(cv2.resize(over(base(S,idx(S,f/FPS/nhip),v,f/FPS/nhip),ov),(405,720),interpolation=cv2.INTER_AREA))
            while len(P)%5: P.append(np.zeros_like(P[0]))
            cv2.imwrite(str(job/'out/xem-truoc.jpg'),np.vstack([np.hstack(P[i:i+5]) for i in range(0,len(P),5)]),[1,88]); return
        N=nf+TAIL; cut=[N*i//workers for i in range(workers+1)]; os.makedirs(job/'out/seg',exist_ok=True)
        def go(k):
            a,b=cut[k],cut[k+1]; q=job/f'out/seg/{k}.mp4'
            e=subprocess.Popen([FF,'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-crf','18','-threads','3',str(q)],stdin=subprocess.PIPE)
            it=ovs(html,a,b); cur=next(it)[1]; nx=next(it,None); fr=rd(src,min(a,nf-1),max(1,min(nf,b)-a)); v=None
            for f in range(a,b):
                if nx and f>=nx[0]: cur=nx[1]; nx=next(it,None)
                if f<nf or v is None:
                    v=next(fr,v)
                t=f/FPS/nhip; o=over(base(S,idx(S,t),v,t),cur)
                if f>=nf: o=cv2.convertScaleAbs(o,alpha=1-(f-nf+1)/TAIL)
                e.stdin.write(o.tobytes())
                if tien: tien(N)
            e.stdin.close()
            if e.wait(): raise RuntimeError('ffmpeg')
        with ThreadPoolExecutor(workers) as ex: list(ex.map(go,range(workers)))
        am_thanh(job,S,nhip,N/FPS,src)
        (job/'out/seg/l.txt').write_text(''.join(f"file '{k}.mp4'\n" for k in range(workers)))
        loc=f'pan=stereo|c0=c0|c1=c0,volume={GAIN+giong:.2f}dB'; lim='alimiter=limit=0.8:attack=3:release=60:level=false'; D=N/FPS
        am=['-map','1:a','-af',f'{loc},{lim}'] if not nhac else ['-filter_complex',f'[1:a]{loc}[g];[2:a]aresample=48000,aformat=channel_layouts=stereo,volume={nhac[1]},atrim=0:{D:.3f},afade=t=out:st={max(0,D-2):.3f}:d=2[n];[g][n]amix=inputs=2:duration=first:normalize=0,{lim}[a]','-map','[a]']
        subprocess.run([FF,'-v','error','-y','-f','concat','-i',str(job/'out/seg/l.txt'),'-i',str(job/'out/mix.wav')]+(['-stream_loop','-1','-i',str(nhac[0])] if nhac else [])+['-map','0:v']+am+['-c:v','copy','-c:a','aac','-b:a','192k','-ar','48000','-movflags','+faststart',str(ra)],check=True)
        for k in range(workers): (job/f'out/seg/{k}.mp4').unlink()
        (job/'out/mix.wav').unlink()
    finally: html.unlink(missing_ok=True)
def am_thanh(job,S,nhip,tot,src=None):
    pcm=lambda f:np.frombuffer(subprocess.check_output([FF,'-v','error','-i',str(f),'-ac','1','-ar','48000','-f','f32le','-']),np.float32)
    v=pcm(src or job/'public/raw/tight.mp4'); n=int(tot*48000); m=np.zeros(n,np.float32); m[:min(n,len(v))]=v[:n]
    rms=np.sqrt((v**2).mean()); ting=pcm(T.parents[1]/'assets/sfx/item-reveal.wav'); ting=ting/np.abs(ting).max()*rms*.75
    r=np.random.default_rng(1); k=int(.34*48000); w=np.convolve(r.standard_normal(k),np.ones(26)/26,'same')*np.sin(np.linspace(0,np.pi,k))**2; w=(w/np.abs(w).max()*rms*.7).astype(np.float32)
    def add(x,t):
        a=int(max(0,t)*48000); b=min(n,a+len(x)); m[a:b]+=x[:b-a] if b>a else 0
    for i,s in enumerate(S):
        if i and S[i-1]['kind']!=s['kind']: add(w,s['a']*nhip-.1)
        for t in s['sfx']: add(ting,t*nhip)
        if s.get('pill'): add(ting,s['pill'][0]*nhip)
    pk=np.abs(m).max(); m*=min(1,.84/pk)
    global GAIN; GAIN=max(0,-18.5-20*np.log10(np.sqrt((m**2).mean())))   # kéo tiếng nhỏ lên ~-18,5 dB
    with wave.open(str(job/'out/mix.wav'),'wb') as o: o.setnchannels(1);o.setsampwidth(2);o.setframerate(48000);o.writeframes((np.clip(m,-1,1)*32767).astype('<i2').tobytes())
