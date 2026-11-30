/*
 * Service worker de BowlingClub: recibe las notificaciones push (también con la web cerrada)
 * y abre la página correspondiente al tocarlas.
 */
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', event => event.waitUntil(self.clients.claim()));

self.addEventListener('push', event => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch (e) {
    data = { body: event.data ? event.data.text() : '' };
  }
  const options = {
    body: data.body || '',
    icon: '/static/icons/icon-192.png',
    badge: '/static/icons/badge-96.png',   // icono pequeño de la barra de Android
    data: { url: data.url || '/rooms' },
    timestamp: Date.now(),
  };
  if (data.tag) {
    options.tag = data.tag;                // un aviso nuevo del mismo tipo sustituye al anterior
    options.renotify = true;
  }
  // iOS exige que cada push muestre una notificación
  event.waitUntil(self.registration.showNotification(data.title || 'BowlingClub', options));
});

self.addEventListener('notificationclick', event => {
  event.notification.close();
  const url = new URL((event.notification.data && event.notification.data.url) || '/rooms', self.location.origin).href;
  event.waitUntil((async () => {
    const windows = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const w of windows) {
      if (w.url === url && 'focus' in w) return w.focus();
    }
    for (const w of windows) {
      if ('navigate' in w) {
        await w.navigate(url);
        return w.focus();
      }
    }
    return self.clients.openWindow(url);
  })());
});

// Si el navegador renueva la suscripción por su cuenta, se avisa al servidor para no perder los avisos
self.addEventListener('pushsubscriptionchange', event => {
  event.waitUntil((async () => {
    const old = event.oldSubscription;
    const fresh = event.newSubscription || (old && await self.registration.pushManager.subscribe(old.options));
    if (!old || !fresh) return;
    const json = fresh.toJSON();
    await fetch('/api/push/resubscribe', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ old_endpoint: old.endpoint, subscription: { endpoint: json.endpoint, keys: json.keys } }),
    });
  })());
});
