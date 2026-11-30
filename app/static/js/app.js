/*
 * Funciones comunes a todas las pantallas: sesión, avisos de logros, estilo elegido y menú del avatar.
 */
function getAuthToken() {
    return localStorage.getItem('token');
}

function checkAuth(requireAuth = true) {
    const token = getAuthToken();
    if (requireAuth && !token) {
        window.location.href = '/';
    } else if (!requireAuth && token) {
        window.location.href = '/rooms';
    } else if (token) {
        syncTheme();
        setTimeout(checkNewAchievements, 500);
        refreshPushSubscription();
    }
}

// Si este navegador ya tenía las notificaciones activadas, se recuerda al servidor (una vez al día)
function refreshPushSubscription() {
    try {
        const last = +localStorage.getItem('pushRefreshedAt') || 0;
        if (!window.BowlingPush || Date.now() - last < 24 * 3600 * 1000) return;
        localStorage.setItem('pushRefreshedAt', Date.now());
        BowlingPush.refresh();
    } catch (e) { /* sin almacenamiento */ }
}

// ---- Avisos de logros (estilo Steam) ----
const ACH_TIER_COLORS = { 1: '#cd7f32', 2: '#c0c0c0', 3: '#ffd700' };
const ACH_LEVELS = { 1: 'Bronce', 2: 'Plata', 3: 'Oro' };
window.__achQueue = window.__achQueue || [];

function showAchievementToasts(list) {
    if (!list || !list.length) return;
    window.__achQueue.push(...list);
    if (!window.__achShowing) nextAchievementToast();
}

function nextAchievementToast() {
    const n = window.__achQueue.shift();
    if (!n) { window.__achShowing = false; return; }
    window.__achShowing = true;
    const el = document.createElement('a');
    el.className = 'ach-toast';
    el.href = '/profile/achievements';
    const tile = document.createElement('div');
    tile.className = 'ach-toast-icon';
    tile.textContent = n.icon;
    if (n.max_level > 1) tile.style.borderColor = ACH_TIER_COLORS[n.level];
    const text = document.createElement('div');
    text.className = 'ach-toast-text';
    const head = document.createElement('div');
    head.className = 'ach-toast-head';
    head.textContent = '¡Logro desbloqueado!';
    const title = document.createElement('div');
    title.className = 'ach-toast-title';
    title.textContent = n.title;
    const sub = document.createElement('div');
    sub.className = 'ach-toast-sub';
    sub.textContent = [n.username || n.full_name, n.max_level > 1 ? 'Nivel ' + ACH_LEVELS[n.level].toLowerCase() : null].filter(Boolean).join(' · ');
    text.append(head, title);
    if (sub.textContent) text.append(sub);
    el.append(tile, text);
    document.body.appendChild(el);
    requestAnimationFrame(() => requestAnimationFrame(() => el.classList.add('show')));
    setTimeout(() => {
        el.classList.remove('show');
        setTimeout(() => { el.remove(); nextAchievementToast(); }, 350);
    }, 3800);
}

async function checkNewAchievements() {
    // Logros de una partida que se acaba de guardar en la página anterior
    let pending = null;
    try {
        const saved = sessionStorage.getItem('pendingAchToasts');
        sessionStorage.removeItem('pendingAchToasts');
        pending = saved ? JSON.parse(saved) : [];
    } catch (e) { /* sin sessionStorage: se usa la copia en memoria */ }
    if (pending === null) pending = window.__pendingAchToasts || [];
    window.__pendingAchToasts = [];
    showAchievementToasts(pending);
    // Logros conseguidos en partidas que ha apuntado otra persona
    if (window.__achCheckedAt && Date.now() - window.__achCheckedAt < 15000) return;
    window.__achCheckedAt = Date.now();
    try {
        const res = await fetch('/api/users/me/achievements/unseen', { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
        if (res.ok) showAchievementToasts(await res.json());
    } catch (e) { console.error(e); }
}

async function logout() {
    try { if (window.BowlingPush) await BowlingPush.forget(); } catch (e) { /* sin red */ }
    localStorage.removeItem('token');
    localStorage.removeItem('pushRefreshedAt');
    localStorage.removeItem('bcMe');
    window.location.href = '/';
}


// ---------- Estilo de la web ----------
// La página se pinta en el servidor según la cookie «bc_theme»; el estilo de verdad está en la cuenta.
function setThemeCookie(id) {
    document.cookie = `bc_theme=${encodeURIComponent(id)}; Max-Age=${5 * 365 * 24 * 3600}; Path=/; SameSite=Lax`;
}

async function syncTheme() {
    // Una vez por sesión del navegador: si la cuenta tiene otro estilo (elegido en otro móvil), se cambia
    try {
        if (sessionStorage.getItem('bcThemeSynced')) return;
        sessionStorage.setItem('bcThemeSynced', '1');
    } catch (e) { return; }
    try {
        const res = await fetch('/api/users/me/theme', { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
        if (!res.ok) return;
        const data = await res.json();
        if (window.BC && data.theme !== BC.theme) { setThemeCookie(data.theme); location.reload(); }
    } catch (e) { /* sin red: se queda el de la cookie */ }
}

async function chooseTheme(id) {
    if (!window.BC || id === BC.theme) return;
    try {
        const res = await fetch('/api/users/me/theme', {
            method: 'PUT', headers: { 'Authorization': `Bearer ${getAuthToken()}`, 'Content-Type': 'application/json' },
            body: JSON.stringify({ theme: id })
        });
        if (!res.ok) throw new Error();
    } catch (e) { /* sin red: al menos se cambia en este navegador */ }
    setThemeCookie(id);
    location.reload();
}

// Tras iniciar sesión: el estilo de la cuenta antes de entrar, para no ver un parpadeo
async function loadAccountTheme(token) {
    try {
        const res = await fetch('/api/users/me/theme', { headers: { 'Authorization': `Bearer ${token}` } });
        if (res.ok) setThemeCookie((await res.json()).theme);
        sessionStorage.setItem('bcThemeSynced', '1');
    } catch (e) { /* se sincroniza luego */ }
}

// ---------- Menú del avatar ----------
function userMenu() {
    return {
        open: false,
        name: '',
        theme: (window.BC && BC.theme) || 'clasico',
        themes: (window.BC && BC.themes) || [],
        get initial() { return (this.name || '?').trim().charAt(0).toUpperCase(); },
        init() {
            try { this.name = (JSON.parse(localStorage.getItem('bcMe') || '{}').username) || ''; } catch (e) {}
            if (!getAuthToken()) return;
            fetch('/api/users/me', { headers: { 'Authorization': `Bearer ${getAuthToken()}` } })
                .then(r => r.ok ? r.json() : null)
                .then(u => { if (u) { this.name = u.username; try { localStorage.setItem('bcMe', JSON.stringify({ username: u.username })); } catch (e) {} } })
                .catch(() => {});
        },
        pick(id) { this.theme = id; chooseTheme(id); },
    };
}
