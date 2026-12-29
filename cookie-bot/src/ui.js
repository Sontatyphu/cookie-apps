import APP_HTML from './app.html';
import PRIVACY_HTML from './privacy.html';

export { APP_HTML, PRIVACY_HTML };

export const MANIFEST = {
  name: 'Cookie Bot',
  short_name: 'Cookie Bot',
  description: 'Tự trả lời comment và nhắn inbox cho fanpage',
  start_url: '/app',
  display: 'standalone',
  background_color: '#faf6f1',
  theme_color: '#7a4a1f',
  icons: [{ src: '/icon.svg', sizes: 'any', type: 'image/svg+xml', purpose: 'any maskable' }],
};

export const ICON_SVG = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">
<rect width="512" height="512" rx="112" fill="#7a4a1f"/>
<circle cx="256" cy="268" r="168" fill="#e8b878"/>
<path d="M256 100a168 168 0 0 1 166 142c-22 4-40-10-44-30-24 10-50-6-50-32-30 2-50-24-40-52-14-4-26-14-32-28z" fill="#7a4a1f" opacity=".18"/>
<circle cx="196" cy="214" r="20" fill="#4a2a10"/><circle cx="300" cy="196" r="16" fill="#4a2a10"/>
<circle cx="330" cy="292" r="22" fill="#4a2a10"/><circle cx="220" cy="320" r="18" fill="#4a2a10"/>
<circle cx="270" cy="372" r="14" fill="#4a2a10"/><circle cx="168" cy="282" r="12" fill="#4a2a10"/>
</svg>`;

// Service worker tối thiểu để điện thoại cho phép "Thêm vào màn hình chính". Không cache dữ liệu.
export const SW_JS = `self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});`;
