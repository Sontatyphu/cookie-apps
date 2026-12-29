"""Làm mịn da tương đương CapCut "Làm mịn 35%" (đo khớp với bản xuất CapCut của video 0045-0048, 22/12/2026).
Chỉ tác động vùng màu da; không đổi hình dáng mặt, không tô môi, không làm trắng răng.
- kem-cam-serif: kem.py tự gọi, KHÔNG chạy thêm lần nữa.
- Kiểu dựng khác: chạy trên tight.mp4 TRƯỚC khi dựng (chạy sau sẽ dính chữ và đồ hoạ màu cam):
  python3 lam_min.py jobs/x/public/raw/tight.mp4 jobs/x/public/raw/tight-min.mp4 [--muc 35]"""
import sys,subprocess,argparse
from pathlib import Path
import numpy as np, cv2
def _gf(I,r,e):
    k=(2*r+1,)*2; m=cv2.blur(I,k); v=cv2.blur(I*I,k)-m*m; a=v/(v+e); return cv2.blur(a,k)*I+cv2.blur(m-a*m,k)
def _da(yc):
    h,w=yc.shape[:2]; s=cv2.GaussianBlur(cv2.resize(yc,(w//4,h//4),interpolation=cv2.INTER_AREA).astype(np.float32),(0,0),1); Y,R,B=cv2.split(s)
    m=np.clip((R-136)/6,0,1)*np.clip((172-R)/6+1,0,1)*np.clip((127-B)/6,0,1)*np.clip((Y-55)/25,0,1)
    return cv2.resize(cv2.GaussianBlur(m,(0,0),.8),(w,h),interpolation=cv2.INTER_LINEAR)
def lam_min(bgr,muc=35):
    if not muc: return bgr
    yc=cv2.cvtColor(bgr,cv2.COLOR_BGR2YCrCb); y=yc[...,0].astype(np.float32)/255; d=_gf(y,14,.0008)-y
    d*=np.where(d>0,np.float32(.94),np.float32(.36))*(muc/35)
    yc[...,0]=np.clip((y+_da(yc)*d)*255+.5,0,255).astype(np.uint8); return cv2.cvtColor(yc,cv2.COLOR_YCrCb2BGR)
def main():
    p=argparse.ArgumentParser(); p.add_argument('vao'); p.add_argument('ra'); p.add_argument('--muc',type=float,default=35); a=p.parse_args()
    if Path(a.vao).resolve()==Path(a.ra).resolve(): sys.exit('Không ghi đè file vào')
    B=Path(__file__).resolve().parents[1]/'.runtime/bin'; pr=lambda e:subprocess.check_output([str(B/'ffprobe'),'-v','error','-select_streams','v:0','-show_entries',f'stream={e}','-of','csv=p=0:s=x',a.vao]).decode().split()[0].strip('x')
    w,h=map(int,pr('width,height').split('x')); fps=pr('r_frame_rate')
    i=subprocess.Popen([str(B/'ffmpeg'),'-v','error','-i',a.vao,'-map','0:v:0','-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE)
    o=subprocess.Popen([str(B/'ffmpeg'),'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{w}x{h}','-r',fps,'-i','-','-i',a.vao,'-map','0:v','-map','1:a?','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-c:v','libx264','-preset','veryfast','-crf','15','-c:a','copy','-movflags','+faststart',a.ra],stdin=subprocess.PIPE)
    n=0
    while len(b:=i.stdout.read(w*h*3))==w*h*3: o.stdin.write(lam_min(np.frombuffer(b,np.uint8).reshape(h,w,3),a.muc).tobytes()); n+=1
    o.stdin.close()
    if i.wait() or o.wait() or not n: sys.exit('ffmpeg lỗi')
    print('xong',n,'khung')
if __name__=='__main__': main()
