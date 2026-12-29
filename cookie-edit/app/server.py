"""Máy chủ của app edit, chỉ chạy trong máy này: python3 app/server.py  ->  http://127.0.0.1:8791"""
import json,os,re,subprocess,sys,threading,traceback,urllib.parse,uuid,shutil,mimetypes
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
import duan as D
CONG=int(os.environ.get('COOKIE_CONG',8791)); HOST={f'127.0.0.1:{CONG}',f'localhost:{CONG}'}; ROOT=D.ROOT; APP=Path(__file__).resolve().parent
QUEN=ROOT/'assets/nhac-nen.mp3'   # tự đặt file nhạc của bạn vào đây
VIEC={}; KHOA=threading.Lock()   # mỗi lúc chỉ một việc nặng
DUOI={'.png','.jpg','.jpeg','.webp','.mp3','.m4a','.wav'}
def hop_le(ten):
    if not re.fullmatch(r'[\w.-]+',ten or '') or ten.startswith('.') or not (D.J(ten)/'public/raw').is_dir(): raise ValueError('Không có video này')
    return ten
def tep(p):
    f=(ROOT/p).resolve()
    if not any(f.is_relative_to(ROOT/x) for x in('jobs','output',str(D.T))) or f.suffix.lower() not in DUOI|{'.mp4','.svg','.ttf'} or not f.is_file(): raise FileNotFoundError(p)
    return f
def goi(ten,da): 
    q=D.nhanh(ten,da); return dict(da=da,nhanh=str(q.relative_to(ROOT)),dai=D.dai(q),song=D.song(ten,da))
def chay(fn):
    i=uuid.uuid4().hex[:8]; v=VIEC[i]=dict(tien=0,buoc='Đang chờ',xong=False,loi=None,kq=None)
    def g():
        try:
            with KHOA: v['kq']=fn(v)
        except Exception as e: traceback.print_exc(); v['loi']=str(e) or type(e).__name__
        v['xong']=True
    threading.Thread(target=g,daemon=True).start(); return dict(viec=i)
def mo(ten):
    def f(v):
        v['buoc']='Đang mở video'; da=D.dam_bao(ten); D.tao_nhanh(ten,da,lambda p:v.update(tien=p,buoc='Tạo bản xem nhanh (chỉ lần đầu)')); return dict(goi(ten,da),rev=D.rev(ten))
    return chay(f)
def cat(b):
    ten=hop_le(b['ten'])
    def f(v):
        da=b['da']
        if b['kieu']=='bo': v['buoc']='Đang cắt'; da=D.bo_doan(ten,da,b['t0'],b['t1'])
        else: v['buoc']='Lấy lại từ video gốc'; da=D.lay_lai(ten,da,int(b['i']))
        D.tao_nhanh(ten,da,lambda p:v.update(tien=p)); return goi(ten,da)
    return chay(f)
def xuat(ten):
    def f(v):
        p=subprocess.Popen([sys.executable,str(APP/'duan.py'),'xuat',f'jobs/{ten}'],cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True); L=[]; kq=None
        for l in p.stdout:
            L.append(l); k,_,x=l.strip().partition(' ')
            if k=='TIEN': v['tien']=float(x)
            elif k=='BUOC': v['buoc']=x
            elif k=='XONG': kq=x
        if p.wait() or not kq: print(''.join(L)); raise RuntimeError('Xuất lỗi: '+(L[-1].strip()[:200] if L else ''))
        return dict(file=kq)
    return chay(f)
def ds():
    o=[]
    for j in sorted((ROOT/'jobs').iterdir()):
        if (j/D.GOC).exists() and (j/'out/segments.json').exists() and ((j/'du-an.json').exists() or ((j/'canh.py').exists() and 'kem import' in (j/'canh.py').read_text())): o.append(dict(ten=j.name,mo=(j/'du-an.json').exists()))
    return o
class H(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(s,*a): pass
    def tra(s,b,ct='application/json; charset=utf-8',ma=200):
        b=b if isinstance(b,bytes) else (b if isinstance(b,str) else json.dumps(b,ensure_ascii=False)).encode()
        s.send_response(ma); s.send_header('Content-Type',ct); s.send_header('Content-Length',str(len(b))); s.send_header('Cache-Control','no-store'); s.end_headers(); s.wfile.write(b)
    def gui(s,f):
        n=f.stat().st_size; a,b=0,n-1; m=re.fullmatch(r'bytes=(\d*)-(\d*)',s.headers.get('Range') or '')
        if m and (m[1] or m[2]):
            a,b=(int(m[1]),min(n-1,int(m[2])) if m[2] else n-1) if m[1] else (max(0,n-int(m[2])),n-1)
            if a>b: s.send_response(416); s.send_header('Content-Length','0'); s.end_headers(); return
            s.send_response(206); s.send_header('Content-Range',f'bytes {a}-{b}/{n}')
        else: s.send_response(200)
        s.send_header('Content-Type',mimetypes.guess_type(f.name)[0] or 'application/octet-stream'); s.send_header('Accept-Ranges','bytes'); s.send_header('Content-Length',str(b-a+1)); s.end_headers()
        with open(f,'rb') as h:
            h.seek(a); c=b-a+1
            while c>0 and (x:=h.read(min(c,1<<18))): s.wfile.write(x); c-=len(x)
    def chan(s):
        o=s.headers.get('Origin'); return s.headers.get('Host') not in HOST or (o and o.split('://')[-1] not in HOST)
    def xu(s,fn):
        if s.chan(): s.close_connection=True; return s.tra(dict(loi='Không được phép'),ma=403)
        try: fn()
        except (BrokenPipeError,ConnectionResetError): s.close_connection=True
        except FileNotFoundError: s.tra(dict(loi='Không tìm thấy'),ma=404)
        except Exception as e: traceback.print_exc(); s.tra(dict(loi=str(e)),ma=400)
    def do_GET(s): s.xu(s.get)
    def do_POST(s): s.xu(s.post)
    def get(s):
        u=urllib.parse.urlparse(s.path); q=dict(urllib.parse.parse_qsl(u.query)); p=u.path
        if p=='/': s.tra((APP/'index.html').read_bytes(),'text/html; charset=utf-8')
        elif p=='/api/ds': s.tra(ds())
        elif p=='/api/rev': s.tra(dict(rev=D.rev(hop_le(q['ten']))))
        elif p=='/api/viec': s.tra(VIEC[q['id']])
        elif p=='/tep': s.gui(tep(q['p']))
        elif p=='/ting.wav': s.gui(D.T.parents[1]/'assets/sfx/item-reveal.wav')
        elif p.startswith('/mau/'): s.gui(tep(D.T/Path(p).name))
        else: raise FileNotFoundError
    def post(s):
        u=urllib.parse.urlparse(s.path); q=dict(urllib.parse.parse_qsl(u.query)); n=int(s.headers.get('Content-Length') or 0)
        if n>80<<20: s.close_connection=True; raise ValueError('File lớn quá 80 MB')
        raw=s.rfile.read(n)
        if u.path=='/api/tai-len':
            ten=hop_le(q['ten']); g=Path(q['name']); d=g.suffix.lower()
            if d not in DUOI: raise ValueError('Chỉ nhận ảnh PNG, JPG, WEBP hoặc nhạc MP3, M4A, WAV')
            f=D.J(ten)/'app/tep'/(re.sub(r'[^\w-]+','-',g.stem)[:40]+'-'+uuid.uuid4().hex[:6]+d); f.parent.mkdir(parents=True,exist_ok=True); f.write_bytes(raw); r=dict(src=str(f.relative_to(ROOT)))
            if d not in('.mp3','.m4a','.wav'):
                im=D.cv2.imread(str(f))
                if im is None: f.unlink(); raise ValueError('Không đọc được ảnh này')
                r.update(w=im.shape[1],h=im.shape[0])
            return s.tra(r)
        b=json.loads(raw or b'{}')
        if u.path=='/api/mo': s.tra(mo(hop_le(b['ten'])))
        elif u.path=='/api/trang': s.tra(D.trang(b['da'],b['dai']),'text/html; charset=utf-8')
        elif u.path=='/api/luu':
            ten=hop_le(b['ten'])
            if b['rev']!=D.rev(ten): return s.tra(dict(loi='Dự án vừa được sửa ở nơi khác'),ma=409)
            if not b['da'].get('canh'): raise ValueError('Dự án trống')
            D.dung_S(b['da']); s.tra(dict(rev=D.luu(ten,b['da'])))
        elif u.path=='/api/cat': s.tra(cat(b))
        elif u.path=='/api/xuat': s.tra(xuat(hop_le(b['ten'])))
        elif u.path=='/api/nhac-quen':
            ten=hop_le(b['ten']); f=D.J(ten)/'app/tep/nhac-quen.mp3'
            if not QUEN.exists(): raise ValueError('Không tìm thấy bài nhạc quen')
            f.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(QUEN,f); s.tra(dict(src=str(f.relative_to(ROOT))))
        elif u.path=='/api/mo-thu-muc': subprocess.run(['open','-R',str(tep(b['p']))]); s.tra({})
        else: raise FileNotFoundError
if __name__=='__main__': 
    print(f'http://127.0.0.1:{CONG}',flush=True); ThreadingHTTPServer(('127.0.0.1',CONG),H).serve_forever()
