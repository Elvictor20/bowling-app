/*
 * Web instalable y notificaciones push en el navegador.
 * En iPhone las notificaciones solo funcionan si la web se ha añadido a la pantalla de inicio
 * (Compartir → Añadir a pantalla de inicio) y se abre desde ese icono (iOS 16.4 o posterior).
 */
(function () {
  'use strict';

  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('/sw.js').catch(e => console.warn('Service worker no registrado:', e));
    });
  }

  const ua = navigator.userAgent || '';
  const isIOS = /iPad|iPhone|iPod/.test(ua) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1);
  const standalone = () => window.matchMedia('(display-mode: standalone)').matches || navigator.standalone === true;

  function urlBase64ToUint8Array(base64) {
    const padding = '='.repeat((4 - (base64.length % 4)) % 4);
    const raw = atob((base64 + padding).replace(/-/g, '+').replace(/_/g, '/'));
    return Uint8Array.from([...raw].map(c => c.charCodeAt(0)));
  }

  const authHeaders = () => ({ 'Authorization': `Bearer ${localStorage.getItem('token')}`, 'Content-Type': 'application/json' });

  async function registration() {
    const reg = await navigator.serviceWorker.getRegistration('/');
    return reg || navigator.serviceWorker.register('/sw.js');
  }

  window.BowlingPush = {
    isIOS,
    standalone,
    // Estado en este dispositivo: unsupported | ios-needs-install | denied | off | on
    async state() {
      const supported = 'serviceWorker' in navigator && 'PushManager' in window && 'Notification' in window;
      if (!supported) return isIOS && !standalone() ? 'ios-needs-install' : 'unsupported';
      if (Notification.permission === 'denied') return 'denied';
      const reg = await navigator.serviceWorker.getRegistration('/');
      const sub = reg && await reg.pushManager.getSubscription();
      return sub ? 'on' : 'off';
    },
    // Llamar directamente desde el toque en un botón: iOS solo deja pedir permiso así
    async enable(publicKey) {
      const permission = await Notification.requestPermission();
      if (permission !== 'granted') throw new Error(permission === 'denied' ? 'denied' : 'dismissed');
      const reg = await registration();
      await navigator.serviceWorker.ready;
      let sub = await reg.pushManager.getSubscription();
      if (!sub) {
        sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlBase64ToUint8Array(publicKey) });
      }
      const json = sub.toJSON();
      const res = await fetch('/api/push/subscriptions', {
        method: 'POST', headers: authHeaders(),
        body: JSON.stringify({ endpoint: json.endpoint, keys: json.keys, user_agent: ua.slice(0, 300) }),
      });
      if (!res.ok) throw new Error((await res.json()).detail || 'No se ha podido guardar la suscripción');
      return res.json();
    },
    async disable() {
      const reg = await navigator.serviceWorker.getRegistration('/');
      const sub = reg && await reg.pushManager.getSubscription();
      if (!sub) return;
      await fetch('/api/push/subscriptions', { method: 'DELETE', headers: authHeaders(), body: JSON.stringify({ endpoint: sub.endpoint }) });
      await sub.unsubscribe();
    },
    // Al cerrar sesión, el servidor deja de mandar a este navegador los avisos de esa cuenta
    async forget() {
      if (!('serviceWorker' in navigator)) return;
      const reg = await navigator.serviceWorker.getRegistration('/');
      const sub = reg && await reg.pushManager.getSubscription();
      if (!sub) return;
      await fetch('/api/push/subscriptions', { method: 'DELETE', headers: authHeaders(), keepalive: true,
        body: JSON.stringify({ endpoint: sub.endpoint }) }).catch(() => {});
    },
    // Si el usuario ya tenía las notificaciones activadas en este navegador, vuelve a mandar la suscripción
    // (por ejemplo, después de iniciar sesión con otra cuenta en el mismo móvil)
    async refresh() {
      if (!('serviceWorker' in navigator) || !('Notification' in window) || Notification.permission !== 'granted') return;
      const reg = await navigator.serviceWorker.getRegistration('/');
      const sub = reg && await reg.pushManager.getSubscription();
      if (!sub || !localStorage.getItem('token')) return;
      const json = sub.toJSON();
      await fetch('/api/push/subscriptions', { method: 'POST', headers: authHeaders(),
        body: JSON.stringify({ endpoint: json.endpoint, keys: json.keys, user_agent: ua.slice(0, 300) }) }).catch(() => {});
    },
  };
})();
