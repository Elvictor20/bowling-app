// Billar: mis duelos, crear un duelo y ver un duelo (la misma lógica para todos los estilos)
const BL = {
    WD: ['dom', 'lun', 'mar', 'mié', 'jue', 'vie', 'sáb'],
    MO: ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'],
    pad: n => String(n).padStart(2, '0'),
    dayKey(d) { return d.getFullYear() + '-' + this.pad(d.getMonth() + 1) + '-' + this.pad(d.getDate()); },
    timeKey(d) { return this.pad(d.getHours()) + ':' + this.pad(d.getMinutes()); },
    names(team) {
        const n = (team || []).map(p => p.username);
        return n.length < 2 ? (n[0] || '') : n.slice(0, -1).join(', ') + ' y ' + n[n.length - 1];
    },
    esc: t => String(t).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]),
    // Los mismos nombres que names(), pero cada uno lleva a su perfil
    links(team) {
        const n = (team || []).map(p => `<a class="bc-plink" href="/players/${p.id}">${this.esc(p.username)}</a>`);
        return n.length < 2 ? (n[0] || '') : n.slice(0, -1).join(', ') + ' y ' + n[n.length - 1];
    },
    plural(team) { return (team || []).length > 1; },
    title(d) { return d.name || this.names(d.team_a) + ' vs ' + this.names(d.team_b); },
    oneVsOne(d) { return d.team_a.length === 1 && d.team_b.length === 1; },
    leader(d) { return d.wins_a > d.wins_b ? 'A' : d.wins_b > d.wins_a ? 'B' : null; },
    verdict(d) {
        if (!d.games_played) return 'Todavía no se ha jugado ninguna partida';
        const A = this.names(d.team_a), B = this.names(d.team_b);
        if (d.wins_a === d.wins_b) return this.oneVsOne(d) ? 'Empate: aquí nadie es el padre de nadie' : 'Van empatados';
        const aWins = d.wins_a > d.wins_b, w = aWins ? A : B, l = aWins ? B : A, diff = Math.abs(d.wins_a - d.wins_b);
        if (this.oneVsOne(d)) return w + ' es el padre de ' + l;
        return w + (this.plural(aWins ? d.team_a : d.team_b) ? ' van' : ' va') + ' ganando por ' + diff;
    },
    when(iso) {
        const d = new Date(iso), today = new Date(); today.setHours(0, 0, 0, 0);
        const day = new Date(d); day.setHours(0, 0, 0, 0);
        const diff = Math.round((today - day) / 86400000);
        const label = diff === 0 ? 'Hoy' : diff === 1 ? 'Ayer'
            : this.WD[d.getDay()] + ' ' + d.getDate() + ' ' + this.MO[d.getMonth()] + (d.getFullYear() !== today.getFullYear() ? ' ' + d.getFullYear() : '');
        return label + ' · ' + this.timeKey(d);
    },
    shortDay(iso) { const d = new Date(iso); return d.getDate() + ' ' + this.MO[d.getMonth()]; },
    gameTitle(d, g) {
        if (g.result === 'DRAW') return 'Empate';
        return 'Gana ' + this.names(g.result === 'A' ? d.team_a : d.team_b);
    },
    gameReason(d, g) {
        if (g.result === 'DRAW') return 'La negra se sacó y se volvió a meter bien';
        if (g.reason === 'ALL') return (this.plural(g.result === 'A' ? d.team_a : d.team_b) ? 'Metieron' : 'Metió') + ' todas y la negra';
        const loser = g.result === 'A' ? d.team_b : d.team_a;
        return this.names(loser) + (this.plural(loser) ? ' metieron' : ' metió') + ' la negra antes de tiempo';
    },
    error(data, fallback) {
        return (Array.isArray(data.detail) ? data.detail.map(x => String(x.msg).replace(/^Value error, /, '')).join('. ') : data.detail) || fallback;
    },
    async api(url, opts) {
        const res = await fetch(url, Object.assign({}, opts, {
            headers: Object.assign({ 'Authorization': `Bearer ${getAuthToken()}` }, opts && opts.body ? { 'Content-Type': 'application/json' } : {})
        }));
        if (res.status === 401) { logout(); throw new Error('Sesión caducada'); }
        const data = res.status === 204 ? null : await res.json();
        if (!res.ok) throw new Error(this.error(data || {}, 'No se ha podido completar'));
        return data;
    },
};

// ---------- Mis duelos ----------
function duelsList() {
    return {
        duels: [], loading: true, error: '', BL,
        async init() {
            checkAuth();
            try { this.duels = await BL.api('/api/duels'); } catch (e) { this.error = e.message; }
            this.loading = false;
        },
        card(d) {
            const lead = BL.leader(d);
            return {
                title: BL.title(d), aNames: BL.names(d.team_a), bNames: BL.names(d.team_b), verdict: BL.verdict(d),
                last: d.last_played_at ? 'Última: ' + BL.shortDay(d.last_played_at) : 'Sin partidas',
                leadA: lead === 'A', leadB: lead === 'B', oneVsOne: BL.oneVsOne(d),
            };
        },
    };
}

// ---------- Crear duelo ----------
function duelCreate() {
    return {
        name: '', teamA: [], teamB: [], q: '', results: [], searching: false, error: '', saving: false, meId: null,
        async init() {
            checkAuth();
            try {
                const me = await BL.api('/api/users/me');
                this.meId = me.id;
                this.teamA = [{ id: me.id, username: me.username, full_name: me.full_name }];
            } catch (e) { this.error = e.message; }
        },
        get taken() { return this.teamA.concat(this.teamB).map(u => u.id); },
        get canCreate() { return this.teamA.length > 0 && this.teamB.length > 0 && !this.saving; },
        get placeholder() {
            return this.teamA.length && this.teamB.length ? BL.names(this.teamA) + ' vs ' + BL.names(this.teamB) : 'Por ejemplo: El pique del verano';
        },
        label(u) { return u.username + (u.id === this.meId ? ' (tú)' : ''); },
        async search() {
            const q = this.q.trim();
            clearTimeout(this._t);
            if (q.replace(/^@/, '').length < 2) { this.results = []; this.searching = false; return; }
            this.searching = true;
            this._t = setTimeout(async () => {
                try {
                    const list = await BL.api('/api/users/search?q=' + encodeURIComponent(q));
                    if (q === this.q.trim()) this.results = list;
                } catch (e) { this.results = []; }
                this.searching = false;
            }, 250);
        },
        get visibleResults() { return this.results.filter(u => !this.taken.includes(u.id)); },
        add(u, side) {
            if (this.taken.includes(u.id) || (side === 'A' ? this.teamA : this.teamB).length >= 4) return;
            (side === 'A' ? this.teamA : this.teamB).push(u);
            this.q = ''; this.results = [];
        },
        remove(u, side) {
            if (side === 'A') this.teamA = this.teamA.filter(x => x.id !== u.id);
            else this.teamB = this.teamB.filter(x => x.id !== u.id);
        },
        async create() {
            if (!this.canCreate) return;
            this.saving = true; this.error = '';
            try {
                const duel = await BL.api('/api/duels', { method: 'POST', body: JSON.stringify({
                    name: this.name, team_a: this.teamA.map(u => u.id), team_b: this.teamB.map(u => u.id) }) });
                try { sessionStorage.setItem('bcToast', 'Duelo creado. Ya les aparece a todos sus jugadores.'); } catch (e) {}
                location.href = '/billar/' + duel.id;
            } catch (e) { this.error = e.message; this.saving = false; }
        },
    };
}

// ---------- Un duelo ----------
function duelDetail(duelId) {
    return {
        id: duelId, d: null, loading: true, error: '', BL,
        sheet: false, pick: { winner: null, reason: null, date: '', time: '' }, saving: false, sheetError: '', toast: '',
        async init() {
            checkAuth();
            try { this.d = await BL.api('/api/duels/' + this.id); } catch (e) { this.error = e.message; }
            this.loading = false;
            try { const t = sessionStorage.getItem('bcToast'); if (t) { sessionStorage.removeItem('bcToast'); this.flash(t); } } catch (e) {}
            const fromHash = () => { if (location.hash === '#apuntar') { history.replaceState(null, '', location.pathname); if (this.d) this.openAdd(); } };
            window.addEventListener('hashchange', fromHash);
            fromHash();
        },
        flash(msg) { this.toast = msg; clearTimeout(this._t); this._t = setTimeout(() => { this.toast = ''; }, 2400); },
        get title() { return this.d ? BL.title(this.d) : ''; },
        get aNames() { return this.d ? BL.names(this.d.team_a) : ''; },
        get bNames() { return this.d ? BL.names(this.d.team_b) : ''; },
        get aLinks() { return this.d ? BL.links(this.d.team_a) : ''; },
        get bLinks() { return this.d ? BL.links(this.d.team_b) : ''; },
        get verdict() { return this.d ? BL.verdict(this.d) : ''; },
        get lead() { return this.d ? BL.leader(this.d) : null; },
        get oneVsOne() { return this.d ? BL.oneVsOne(this.d) : false; },
        get drawsText() { return this.d ? (this.d.draws === 1 ? '1 empate' : this.d.draws + ' empates') : ''; },
        get playedText() { return this.d ? this.d.games_played + (this.d.games_played === 1 ? ' partida jugada' : ' partidas jugadas') : ''; },
        get games() {
            if (!this.d) return [];
            return this.d.games.map(g => ({ id: g.id, result: g.result, title: BL.gameTitle(this.d, g), reason: BL.gameReason(this.d, g),
                when: BL.when(g.played_at), by: g.recorded_by, badge: g.result === 'DRAW' ? '=' : g.result }));
        },
        // Apuntar partida
        get todayKey() { return BL.dayKey(new Date()); },
        get yesterdayKey() { return BL.dayKey(new Date(Date.now() - 86400000)); },
        get pickAt() { return this.pick.date && this.pick.time ? new Date(this.pick.date + 'T' + this.pick.time) : null; },
        get inFuture() { return !!this.pickAt && this.pickAt > new Date(); },
        get canSave() { return !!this.pickAt && !this.inFuture && !this.saving && (this.pick.winner === 'DRAW' || (this.pick.winner && this.pick.reason)); },
        get loserBlack() {
            if (!this.d || !this.pick.winner || this.pick.winner === 'DRAW') return '';
            const loser = this.pick.winner === 'A' ? this.d.team_b : this.d.team_a;
            return BL.names(loser) + (BL.plural(loser) ? ' metieron la negra' : ' metió la negra');
        },
        openAdd() {
            const n = new Date();
            this.pick = { winner: null, reason: null, date: BL.dayKey(n), time: BL.timeKey(n) };
            this.sheetError = ''; this.sheet = true;
        },
        setWinner(w) { this.pick.winner = w; if (w === 'DRAW') this.pick.reason = null; },
        setNow() { const n = new Date(); this.pick.date = BL.dayKey(n); this.pick.time = BL.timeKey(n); },
        setYesterday() { this.pick.date = this.yesterdayKey; },
        async save() {
            if (!this.canSave) return;
            this.saving = true; this.sheetError = '';
            try {
                this.d = await BL.api(`/api/duels/${this.id}/games`, { method: 'POST', body: JSON.stringify({
                    result: this.pick.winner, reason: this.pick.winner === 'DRAW' ? null : this.pick.reason, played_at: this.pickAt.toISOString() }) });
                this.sheet = false;
                this.flash('Partida apuntada.');
            } catch (e) { this.sheetError = e.message; }
            this.saving = false;
        },
        async removeLast() {
            if (!this.d || !this.d.games_played) return;
            if (!confirm('¿Borrar la última partida que se apuntó?')) return;
            try { this.d = await BL.api(`/api/duels/${this.id}/games/last`, { method: 'DELETE' }); this.flash('Borrada la última partida apuntada.'); }
            catch (e) { this.flash(e.message); }
        },
    };
}

if (typeof module !== 'undefined' && module.exports) module.exports = { BL };
