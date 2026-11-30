// Logros (la misma lógica para todos los estilos)
const ACH_CATEGORIES = [
    ['all', 'Todas'], ['constancia', 'Constancia'], ['puntuacion', 'Puntuación'], ['plenos', 'Plenos y semiplenos'],
    ['detallado', 'Tirada a tirada'], ['competicion', 'Competición'], ['social', 'Social'], ['secretos', 'Secretos'],
];

function achievementsPage(userId) {
    return {
        userId, page: null, loading: true, error: '',
        filter: 'all', category: 'all', categories: ACH_CATEGORIES,
        goBack() {
            if (!userId) window.location.href = '/profile';
            else if (history.length > 1) history.back();
            else window.location.href = '/rooms';
        },
        async init() {
            checkAuth();
            try {
                const res = await fetch(userId ? `/api/users/${userId}/achievements` : '/api/users/me/achievements', {
                    headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                });
                if (res.status === 401) return logout();
                if (!res.ok) throw new Error('No se han podido cargar los logros');
                this.page = await res.json();
            } catch (e) {
                this.error = e.message;
            } finally {
                this.loading = false;
            }
        },
        // Como en Steam: primero los conseguidos (el más reciente arriba), luego los pendientes del más común al más raro
        get sorted() {
            const a = this.page.achievements.filter(x => !x.hidden);
            const done = a.filter(x => x.unlocked).sort((x, y) => (x.unlocked_at < y.unlocked_at ? 1 : -1));
            const todo = a.filter(x => !x.unlocked).sort((x, y) => y.rarity - x.rarity || (y.progress / y.goal) - (x.progress / x.goal));
            return [...done, ...todo];
        },
        get visible() {
            return this.sorted.filter(a =>
                (this.filter === 'all' || (this.filter === 'unlocked') === a.unlocked) &&
                (this.category === 'all' || a.category === this.category));
        },
        get hiddenCount() { return this.page.achievements.filter(x => x.hidden).length; },
        // Logros con niveles que están en bronce, plata u oro
        tierCount(level) { return this.page.achievements.filter(a => a.max_level > 1 && a.level === level).length; },
        tierColor(level) { return ACH_TIER_COLORS[level]; },
        tileColor(a) {
            if (!a.unlocked) return '#374151';
            return a.max_level > 1 ? ACH_TIER_COLORS[a.level] : '#66c0f4';
        },
        isRare(a) { return !a.hidden && a.rarity > 0 && a.rarity <= 20; },
        pct(v) { return String(v).replace('.', ',') + ' %'; },
        fmt(iso) {
            const d = new Date(iso);
            return d.toLocaleDateString('es-ES', { day: 'numeric', month: 'short', year: 'numeric' }) + ', ' +
                d.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' });
        },
    };
}
