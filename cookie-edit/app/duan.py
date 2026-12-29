"""File dự án của app edit: jobs/<ten>/du-an.json (mọi mốc giờ tính bằng GIÂY trên video đã cắt).
  python3 app/duan.py tao jobs/x         # tạo từ canh.py (không ghi đè dự án đã có)
  python3 app/duan.py xem jobs/x 3 7.5   # ảnh soát tại các giây đó -> jobs/x/app/xem.jpg
  python3 app/duan.py xuat jobs/x        # xuất output/<ten>/<ten>-APP-vN.mp4
Sửa bằng code: from duan import *; da=tai('dji-0048'); ...; luu('dji-0048',da)  -> app đang mở tự nạp lại."""
import sys,os,re,json,html,time,hashlib,subprocess,shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np, cv2
ROOT=Path(__file__).resolve().parents[1]; SK=ROOT/'.claude/skills'; T=SK/'video-editor/templates/kem-cam-serif'
sys.path.insert(0,str(T)); import kem
FF=kem.FF; FP=str(kem.BIN/'ffprobe'); GOC='public/raw/tight.mp4'
esc=lambda x:html.escape(str(x),quote=False); r2=lambda x:round(float(x),2)
def J(ten): return ROOT/'jobs'/Path(ten).name
def tai(ten): return json.loads((J(ten)/'du-an.json').read_text())
def rev(ten): return str((J(ten)/'du-an.json').stat().st_mtime_ns)
def luu(ten,da):
    f=J(ten)/'du-an.json'; cu=J(ten)/'app/ban-cu'; cu.mkdir(parents=True,exist_ok=True)
    if f.exists():
        old=sorted(cu.glob('*.json'))
        if not old or time.time()-old[-1].stat().st_mtime>60:
            shutil.copyfile(f,cu/(time.strftime('%Y%m%d-%H%M%S')+'.json'))
            for o in old[:-39]: o.unlink()
    tmp=f.with_suffix('.tmp'); tmp.write_text(json.dumps(da,ensure_ascii=False,indent=1)); os.replace(tmp,f); return rev(ten)
# ---- đổi mốc giờ ----
def doi_html(h,f):
    h=re.sub(r'data-in="([\d.]+)"',lambda m:f'data-in="{r2(f(float(m[1])))}"',h)
    def p(m): return 'data-path="'+';'.join(','.join([str(r2(f(float(q.split(',')[0]))))]+q.split(',')[1:]) for q in m[1].split(';'))+'"'
    return re.sub(r'data-path="([^"]+)"',p,h)
def doi_gio(da,f):
    g=lambda x:r2(f(float(x))); C=[]
    for c in da['canh']:
        c['a']=g(c['a'])
        for l in c.get('dong',[]): l['t']=g(l['t'])
        if c.get('nut'): c['nut']['t']=g(c['nut']['t'])
        P=[]
        for l in c.get('phude',[]):
            l['t']=g(l['t'])
            if P and P[-1]['t']>=l['t']-.04: P.pop()
            P.append(l)
        if 'phude' in c: c['phude']=P
        if 'mh' in c: c['mh']=dict(html=doi_html(c['mh']['html'],f),ting=[g(x) for x in c['mh']['ting']])
        if c['kieu']=='tin': c['t_in']=g(c['t_in']); c['to']=[[g(x[0])]+list(x[1:]) for x in c['to']]
        if C and C[-1]['a']>=c['a']-.04: c['a']=C[-1]['a']; C.pop()
        C.append(c)
    da['canh']=C; C[0]['a']=0
    for l in da['lop']: l['a']=g(l['a']); l['b']=g(l['b'])
    da['lop']=[l for l in da['lop'] if l['b']-l['a']>.05]; return da
# ---- canh.py -> dự án ----
def tao(ten):
    job=J(ten); goc={k:getattr(kem,k) for k in('face','cream','tin','dung')}; ra={}
    U=lambda x:html.unescape(x)
    kem.face=lambda t,lines,pill=None:dict(kieu='face',a=t,dong=[dict(t=s,mau=c,chu=U(x)) for s,c,x in lines],nut=dict(t=pill[0],chu=U(pill[1])) if pill else None,d={})
    kem.cream=lambda t,k,t1,t2,body,cs:dict(kieu='cream',a=t,k=U(k),t1=U(t1),t2=U(t2),mh=dict(html=body[0],ting=list(body[1])),phude=[dict(t=a,chu=U(x)) for a,x in cs],d={})
    kem.tin=lambda t,anh,t_in,crop=None,to=(),w=620,top=106:dict(kieu='tin',a=t,anh=str(anh),t_in=t_in,crop=list(crop) if crop else None,to=[list(x) for x in to],w=w,top=top,d={})
    kem.dung=lambda job,S,preview=None,workers=3,nhip=1.0,**k:ra.update(S=S,nhip=nhip)
    argv,cwd=sys.argv,os.getcwd(); os.chdir(ROOT); sys.argv=['canh.py']
    try: exec(compile((job/'canh.py').read_text(),str(job/'canh.py'),'exec'),{'__name__':'__main__','__file__':str(job/'canh.py')})
    finally:
        sys.argv=argv; os.chdir(cwd)
        for k,v in goc.items(): setattr(kem,k,v)
    g=json.loads((job/'out/segments.json').read_text()); bia=ROOT/f'output/{job.name}/{job.name}-thumbnail.png'
    da=dict(ten=job.name,video=GOC,segs=g['segments'],toc=g['speed'],min=35,giong=0,nhac=None,bia=str(bia.relative_to(ROOT)) if bia.exists() else None,cap=dict(dx=0,dy=0,s=1),canh=ra['S'],lop=[])
    return doi_gio(da,lambda t:t*ra['nhip'])
def dam_bao(ten):
    if not (J(ten)/'du-an.json').exists(): luu(ten,tao(ten))
    return tai(ten)
# ---- dự án -> trang chữ/đồ hoạ (app xem trước và bản xuất dùng CHUNG) ----
def dung_S(da):
    S=[]
    for c in da['canh']:
        if c['kieu']=='face': s=kem.face(c['a'],[(l['t'],l['mau'],esc(l['chu'])) for l in c['dong']],(c['nut']['t'],esc(c['nut']['chu'])) if c.get('nut') else None)
        elif c['kieu']=='tin': s=kem.tin(c['a'],c['anh'],c['t_in'],c['crop'],c['to'],c['w'],c['top'])
        else: s=kem.cream(c['a'],esc(c['k']),esc(c['t1']),esc(c['t2']),(c['mh']['html'],c['mh']['ting']),[(l['t'],esc(l['chu'])) for l in c['phude']])
        S.append(s)
    return S
FONT={'serif':'800 {}px/1.12 "Playfair Display"','nghieng':'italic 600 {}px/1.12 Newsreader','dam':'800 {}px/1.2 BV','nut':'800 {}px/1.2 BV'}
def them(da,url):
    D={}
    for i,c in enumerate(da['canh']):
        d={k:v for k,v in c.get('d',{}).items()}
        for j,l in enumerate(c.get('dong',[])): d[f'hd|{j}']={k:l[k] for k in('dx','dy','s') if k in l}
        D[i]=d
    o=''
    for l in da['lop']:
        vt=f'position:absolute;pointer-events:auto;left:{float(l["x"])}px;top:{float(l["y"])}px;translate:-50% -50%;'
        if l['loai']=='chu':
            st=vt+'white-space:pre;text-align:center;font:'+FONT[l['font']].format(float(l['co']))+f';color:{esc(l["mau"])};'+('background:'+esc(l.get('nen') or '#F26A1B')+';padding:.55em 1.1em;border-radius:99px;box-shadow:0 14px 44px #0006' if l['font']=='nut' else 'text-shadow:0 4px 18px #0009' if l.get('bong') else '')
            b=f'<div data-fx="pop" data-in="{l["a"]}" data-el="lop|{l["id"]}" style="{html.escape(st)}">{esc(l["chu"])}</div>'
        else: b=f'<img data-fx="pop" data-in="{l["a"]}" data-el="lop|{l["id"]}" src="{html.escape(url(l["src"]))}" style="{vt}width:{float(l["w"])}px;border-radius:{int(l.get("bo",20))}px;box-shadow:0 14px 44px #0005">'
        o+=f'<div class="sc lop" style="pointer-events:none" data-a="{l["a"]}" data-b="{l["b"]}">{b}</div>'
    js='''(D,CAP)=>{const g=(e,k,d)=>{if(!e)return;e.dataset.el=k;if(d&&(d.dx||d.dy))e.style.translate=`${d.dx||0}px ${d.dy||0}px`;if(d&&d.s&&d.s!=1)e.style.scale=d.s};
document.querySelectorAll('.sc:not(.lop)').forEach((s,n)=>{const d=D[n]||{},q=x=>s.querySelector(x);s.querySelectorAll('.hd>.ln').forEach((e,j)=>g(e,`${n}|hd|${j}`,d['hd|'+j]));g(q('.pill'),n+'|nut',d.nut);
s.querySelectorAll('.t>.ln').forEach((e,j)=>{g(e,`${n}|t${j+1}`,d['t'+(j+1)]);if(!e.textContent.trim())e.style.visibility='hidden'});g(q('.k'),n+'|k',d.k);s.querySelectorAll('.cap').forEach(e=>g(e,'cap',CAP));
if(s.classList.contains('cream'))[...s.children].filter(e=>!e.matches('.brand,.k,.t,.cap,.slo')).forEach((e,j)=>e.dataset.el=`${n}|mh|${j}`);if(s.classList.contains('tin'))g(q('.abs'),n+'|bao',d.bao)})}'''
    # .t là khung bao không có kích thước cố định, cho phép bắt chuột vào từng dòng
    return o+f'<script>({js})({json.dumps(D).replace("</","<"+chr(92)+"/")},{json.dumps(da["cap"])})</script>'
def trang(da,end): return kem.trang(dung_S(da),end,1,them(da,lambda s:'/tep?p='+__import__('urllib.parse').parse.quote(s))).replace('<!doctype html>','<!doctype html><base href="/mau/">',1)
# ---- cắt lại / video xem nhanh ----
def video(ten,da): return J(ten)/da['video']
def khoa(ten,da):
    v=video(ten,da); return v.stem+(f'-{int(v.stat().st_mtime)}' if da['video']==GOC else '')
def nhanh(ten,da): return J(ten)/'app'/f'{khoa(ten,da)}.nhanh.mp4'
def dai(f): return float(subprocess.check_output([FP,'-v','error','-select_streams','v:0','-show_entries','stream=duration','-of','csv=p=0',str(f)]).decode().strip().strip(','))
def nguon(ten): return next((J(ten)/'public/raw').glob('source.*'))
def ten_moi(segs): return 'public/raw/tight-app-'+hashlib.md5(json.dumps(segs).encode()).hexdigest()[:8]+'.mp4'
def dam_bao_video(ten,da):
    """Bản cắt đủ nét; chỉ cắt lại từ video gốc khi chưa có. Cùng công thức với tight_cut.py."""
    v=video(ten,da)
    return v if v.exists() else cat_goc(ten,da['segs'],da['toc'],v)
def cat_goc(ten,S,sp,v):
    # -ss trước -i: nhảy thẳng tới đoạn đầu, khỏi giải mã cả video gốc
    f=[]; z=max(0,S[0][0]-1000)/1000; S=[(a-z*1000,b-z*1000) for a,b in S]
    for i,(s,e) in enumerate(S):
        d=(e-s)/1000; f.append(f'[0:v]trim={s/1000}:{e/1000},setpts=PTS-STARTPTS[v{i}];[0:a]atrim={s/1000}:{e/1000},asetpts=PTS-STARTPTS,afade=t=in:d=0.012,afade=t=out:st={max(0,d-.018)}:d=0.018[a{i}]')
    f.append(''.join(f'[v{i}][a{i}]' for i in range(len(S)))+f'concat=n={len(S)}:v=1:a=1[cv][ca];[cv]setpts=PTS/{sp},fps=30,scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,format=yuv420p[v];[ca]atempo={sp},aresample=48000[a]')
    tmp=v.with_suffix('.tam.mp4'); subprocess.run([FF,'-v','error','-y','-ss',str(z),'-t',str(S[-1][1]/1000+1),'-i',str(nguon(ten)),'-filter_complex',';'.join(f),'-map','[v]','-map','[a]','-c:v','libx264','-crf','16','-preset','veryfast','-c:a','aac','-b:a','192k',str(tmp)],check=True); os.replace(tmp,v); return v
QW,QH=720,1280   # nửa trái: hình gốc; nửa phải: làm mịn mức 100 -> app trộn theo % để xem ngay
def tao_nhanh(ten,da,tien=None):
    q=nhanh(ten,da)
    if q.exists(): return q
    return lam_nhanh(dam_bao_video(ten,da),q,tien)
def lam_nhanh(v,q,tien=None):
    n=int(dai(v)*30); q.parent.mkdir(exist_ok=True); tmp=q.with_suffix('.tam.mp4')
    i=subprocess.Popen([FF,'-v','error','-i',str(v),'-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE)
    o=subprocess.Popen([FF,'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{QW*2}x{QH}','-r','30','-i','-','-i',str(v),'-map','0:v','-map','1:a','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','ultrafast','-crf','20','-g','10','-c:a','aac','-b:a','160k','-movflags','+faststart',str(tmp)],stdin=subprocess.PIPE)
    def f(b):
        a=np.frombuffer(b,np.uint8).reshape(1920,1080,3); z=lambda x:cv2.resize(x,(QW,QH),interpolation=cv2.INTER_AREA); return np.hstack([z(a),z(kem.lam_min(a,100))]).tobytes()
    k=0
    with ThreadPoolExecutor(6) as ex:
        while True:
            B=[]
            while len(B)<12 and len(b:=i.stdout.read(1080*1920*3))==1080*1920*3: B.append(b)
            if not B: break
            for x in ex.map(f,B): o.stdin.write(x)
            k+=len(B); tien and tien(k/max(n,1))
    o.stdin.close()
    if o.wait() or i.wait(): raise RuntimeError('Không tạo được video xem nhanh')
    os.replace(tmp,q); return q
def song(ten,da):
    f=nhanh(ten,da); j=f.with_suffix('.json')
    if not j.exists():
        a=np.frombuffer(subprocess.check_output([FF,'-v','error','-i',str(f),'-ac','1','-ar','8000','-f','f32le','-']),np.float32); n=len(a)//160; p=np.abs(a[:n*160]).reshape(n,160).max(1)
        j.write_text(json.dumps([round(float(x),2) for x in p/max(p.max(),.01)]))
    return json.loads(j.read_text())
def bo_doan(ten,da,t0,t1):
    """Bỏ đoạn [t0,t1] giây trên thanh thời gian. Bản xem nhanh cắt ngay; bản nét chỉ cắt lại lúc xuất."""
    q=nhanh(ten,da); D=dai(q); t0=round(max(0,t0)*30)/30; t1=round(min(D,t1)*30)/30
    if t1-t0<.05: raise ValueError('Đoạn chọn quá ngắn')
    if D-(t1-t0)<1: raise ValueError('Không thể cắt gần hết video')
    S=[];p=0
    for a,b in da['segs']:
        L=(b-a)/1000/da['toc']; x,y=max(t0,p)-p,min(t1,p+L)-p
        if y<=x: S.append([a,b])
        else:
            for u,w in((a,a+x*1000*da['toc']),(a+y*1000*da['toc'],b)):
                if w-u>=60: S.append([round(u),round(w)])
        p+=L
    da['segs']=S; da['video']=ten_moi(S); m=nhanh(ten,da)
    if not m.exists():
        P=[(x,y) for x,y in((0,t0),(t1,D)) if y-x>.02]; tmp=m.with_suffix('.tam.mp4')
        f=';'.join(f'[0:v]trim={x}:{y},setpts=PTS-STARTPTS[v{i}];[0:a]atrim={x}:{y},asetpts=PTS-STARTPTS,afade=t=in:d=0.012[a{i}]' for i,(x,y) in enumerate(P))+';'+''.join(f'[v{i}][a{i}]' for i in range(len(P)))+f'concat=n={len(P)}:v=1:a=1[v][a]'
        subprocess.run([FF,'-v','error','-y','-i',str(q),'-filter_complex',f,'-map','[v]','-map','[a]','-c:v','libx264','-preset','ultrafast','-crf','18','-g','10','-c:a','aac','-b:a','160k','-movflags','+faststart',str(tmp)],check=True); os.replace(tmp,m)
    return doi_gio(da,lambda t:t if t<t0 else t0 if t<t1 else t-(t1-t0))
def lay_lai(ten,da,i):
    """Lấy lại phần đã cắt giữa đoạn i và i+1."""
    S=[list(x) for x in da['segs']]; p=sum(b-a for a,b in S[:i+1])/1000/da['toc']; L=(S[i+1][0]-S[i][1])/1000/da['toc']
    if L<=0: raise ValueError('Chỗ này không có gì để lấy lại')
    q=nhanh(ten,da); them_=[[S[i][1],S[i+1][0]]]; S[i:i+2]=[[S[i][0],S[i+1][1]]]; da['segs']=S; da['video']=ten_moi(S); m=nhanh(ten,da)
    if not m.exists():   # chỉ dựng phần lấy lại rồi nối vào bản xem nhanh; bản nét để lúc xuất
        D=dai(q); k=round(p*30)/30; t1,t2=m.with_suffix('.t1.mp4'),m.with_suffix('.t2.mp4'); cat_goc(ten,them_,da['toc'],t1); lam_nhanh(t1,t2)
        tmp=m.with_suffix('.tam.mp4'); f=''.join(f'[{j}:v]trim={x}:{y},setpts=PTS-STARTPTS[v{n}];[{j}:a]atrim={x}:{y},asetpts=PTS-STARTPTS[a{n}];' for n,(j,x,y) in enumerate([(0,0,k),(1,0,dai(t2)),(0,k,D)]))+'[v0][a0][v1][a1][v2][a2]concat=n=3:v=1:a=1[v][a]'
        subprocess.run([FF,'-v','error','-y','-i',str(q),'-i',str(t2),'-filter_complex',f,'-map','[v]','-map','[a]','-c:v','libx264','-preset','ultrafast','-crf','18','-g','10','-c:a','aac','-b:a','160k','-movflags','+faststart',str(tmp)],check=True); os.replace(tmp,m); t1.unlink(); t2.unlink()
    return doi_gio(da,lambda t:t if t<p-.001 else t+L)
# ---- xuất ----
def xuat(ten):
    da=tai(ten); job=J(ten); kem.MIN=float(da['min']); kem.MAU=da.get('mau'); print('BUOC Chuẩn bị video nét',flush=True); v=dam_bao_video(ten,da)
    ra=ROOT/'output'/job.name; ra.mkdir(parents=True,exist_ok=True); k=1
    while (ra/f'{job.name}-APP-v{k}.mp4').exists(): k+=1
    dich=ra/f'{job.name}-APP-v{k}.mp4'; tam=job/'app/xuat-tam.mp4'; tam.parent.mkdir(exist_ok=True); n=[0]
    def tien(N):
        n[0]+=1
        if n[0]%15==0: print(f'TIEN {n[0]/N:.3f}',flush=True)
    nh=da.get('nhac'); print('BUOC Dựng hình',flush=True)
    kem.dung(job,dung_S(da),src=v,ra=tam,them=them(da,lambda s:(ROOT/s).as_uri()),giong=float(da['giong']),nhac=(ROOT/nh['src'],float(nh['muc'])) if nh else None,tien=tien)
    if da.get('bia') and (ROOT/da['bia']).exists():
        print('BUOC Gắn ảnh bìa',flush=True); subprocess.run([sys.executable,str(SK/'thumbnail-chatgpt/scripts/attach_thumbnail.py'),'--video',str(tam),'--thumb',str(ROOT/da['bia']),'--out',str(dich),'--ffmpeg',FF],check=True,stdout=subprocess.DEVNULL); tam.unlink()
    else: os.replace(tam,dich)
    print('XONG',dich.relative_to(ROOT),flush=True)
def xem(ten,gio):
    da=tai(ten); kem.MIN=float(da['min']); kem.MAU=da.get('mau'); job=J(ten); v=dam_bao_video(ten,da); S=dung_S(da); f=kem.page(job,S,dai(v),1,them(da,lambda s:(ROOT/s).as_uri())); P=[]
    try:
        for k,ov in kem.ovs(f,','.join(str(int(t*30)) for t in gio),None):
            t=k/30; P.append(cv2.resize(kem.over(kem.base(S,kem.idx(S,t),next(kem.rd(v,k,1)),t),ov),(405,720),interpolation=cv2.INTER_AREA))
    finally: f.unlink()
    o=job/'app/xem.jpg'; o.parent.mkdir(exist_ok=True); cv2.imwrite(str(o),np.hstack(P)); print(o)
if __name__=='__main__':
    c,ten=sys.argv[1],Path(sys.argv[2]).name
    if c=='tao': dam_bao(ten); print(J(ten)/'du-an.json')
    elif c=='xem': xem(ten,[float(x) for x in sys.argv[3:]])
    elif c=='xuat': xuat(ten)
