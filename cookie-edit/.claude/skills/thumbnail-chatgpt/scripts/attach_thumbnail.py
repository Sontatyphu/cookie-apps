#!/usr/bin/env python3
"""Ghép thumbnail vào video thành bản HOÀN CHỈNH:
  1. Nhúng thumbnail làm ảnh bìa (attached_pic) -> Finder/Photos/YouTube/Drive hiện đúng bìa.
  2. Chèn thumbnail làm khung hình mở đầu (mặc định 0.1s, có tiếng im lặng) -> TikTok/Reels/Facebook
     lấy frame đầu làm cover khi đăng, không cần chọn tay.
  3. Xuất kèm PNG/JPG 1080x1920 cạnh video để upload cover thủ công nếu nền tảng hỏi.

  python3 attach_thumbnail.py --video final.mp4 --thumb thumb.png --out "output/Ten-video-HOAN-CHINH.mp4"
"""
import argparse, subprocess, shutil, json
from pathlib import Path
from PIL import Image, ImageOps

ap = argparse.ArgumentParser()
ap.add_argument('--video', required=True); ap.add_argument('--thumb', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--intro-sec', type=float, default=0.1, help='0 = không chèn khung mở đầu')
ap.add_argument('--ffmpeg', default=None)
a = ap.parse_args()
FF = a.ffmpeg or shutil.which('ffmpeg') or str(Path(__file__).resolve().parents[2] / 'video-editor/.runtime/bin/ffmpeg')
FP = str(Path(FF).with_name('ffprobe')) if Path(FF).with_name('ffprobe').exists() else 'ffprobe'
out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
work = out.parent / (out.stem + '.tmp'); work.mkdir(exist_ok=True)

# chuẩn hoá thumbnail về 1080x1920 (cover, không méo)
cover = work / 'cover.jpg'
im = ImageOps.fit(Image.open(a.thumb).convert('RGB'), (1080, 1920), Image.Resampling.LANCZOS, centering=(0.5, 0.4))
im.save(cover, quality=95)
im.save(out.with_name(out.stem + '-thumbnail.jpg'), quality=95)

src = Path(a.video)
if a.intro_sec > 0:
    body = work / 'with-intro.mp4'
    fc = (f"[0:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p,trim=duration={a.intro_sec}[iv];"
          f"anullsrc=r=48000:cl=stereo,atrim=duration={a.intro_sec}[ia];"
          f"[1:v]scale=1080:1920,setsar=1,fps=30,format=yuv420p[bv];[1:a]aresample=48000,aformat=channel_layouts=stereo[ba];"
          f"[iv][ia][bv][ba]concat=n=2:v=1:a=1[v][a]")
    subprocess.run([FF, '-v', 'error', '-y', '-loop', '1', '-t', str(a.intro_sec + 0.5), '-i', str(cover), '-i', str(src),
                    '-filter_complex', fc, '-map', '[v]', '-map', '[a]', '-c:v', 'libx264', '-crf', '18', '-preset', 'medium',
                    '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '192k', '-ar', '48000', str(body)], check=True)
    src = body
subprocess.run([FF, '-v', 'error', '-y', '-i', str(src), '-i', str(cover), '-map', '0', '-map', '1', '-c', 'copy',
                '-c:v:1', 'mjpeg', '-disposition:v:1', 'attached_pic', '-movflags', '+faststart', str(out)], check=True)
shutil.rmtree(work)
info = subprocess.run([FP, '-v', 'error', '-show_entries', 'stream=index,codec_name,width,height:stream_disposition=attached_pic',
                       '-of', 'json', str(out)], capture_output=True, text=True).stdout
print('OK ->', out); print(info)
