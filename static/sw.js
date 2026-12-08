const CACHE = 'clickcollect-v1';
const ASSETS = ['/', '/static/images/logo.jpg', '/static/images/icon.png'];

self.addEventListener('install', e => {
    e.waitUntil(caches.open(CACHE).then(cache => cache.addAll(ASSETS)));
});

self.addEventListener('fetch', e => {
    e.respondWith(
        caches.match(e.request).then(r => r || fetch(e.request))
    );
});
