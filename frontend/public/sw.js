// Only the public offline page is cached. Authenticated pages, API and user data never are.
const CACHE = 'ritmo-public-v1';
self.addEventListener('install', event => { event.waitUntil(caches.open(CACHE).then(cache => cache.add('/offline.html'))); self.skipWaiting(); });
self.addEventListener('activate', event => { event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(key => key.startsWith('ritmo-public-') && key !== CACHE).map(key => caches.delete(key))))); self.clients.claim(); });
self.addEventListener('fetch', event => {
  if (event.request.mode === 'navigate') event.respondWith(fetch(event.request).catch(() => caches.match('/offline.html')));
});

// Server reminders (Web Push). The payload carries generic text only; tags match the
// alerts shown while the page is open, so one replaces the other instead of duplicating.
self.addEventListener('push', event => {
  let message = {title: 'Ritmo', body: 'Abra o Ritmo para ver.', tag: 'ritmo', url: '/'};
  try { message = {...message, ...event.data.json()}; } catch { /* keep the generic text */ }
  event.waitUntil(self.registration.showNotification(message.title, {
    body: message.body, tag: message.tag, renotify: true, icon: '/icon-192.png', badge: '/icon-192.png',
    data: {url: typeof message.url === 'string' && message.url.startsWith('/') ? message.url : '/'},
  }));
});

// Clicking a notification returns to an open Ritmo window or opens a new one.
self.addEventListener('notificationclick', event => {
  event.notification.close();
  const target = new URL(event.notification.data?.url || '/', self.location.origin).href;
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({type: 'window', includeUncontrolled: true});
    const open = windows.find(client => new URL(client.url).origin === self.location.origin);
    if (open) return open.focus();
    return self.clients.openWindow(target);
  })());
});
