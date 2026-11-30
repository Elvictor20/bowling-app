// Pantalla de una sala (la misma lógica para todos los estilos)
    // Colores de los jugadores: los mismos en el ranking, el historial y las estadísticas
    const PLAYER_COLORS = ['#a78bfa', '#fbbf24', '#34d399', '#38bdf8', '#fb7185', '#fb923c', '#a3e635', '#e879f9', '#2dd4bf', '#f87171'];

    function roomDetail(roomId) {
        return {
            roomId: roomId,
            activeTab: 'leaderboard',
            leaderboard: [],
            topBy: 'average',
            tops: [
                { by: 'average', icon: '⭐', label: 'Puntuación', hint: 'Media por partida', unit: '',
                  note: 'Puntuación = (puntos + 5 por semipleno + 10 por pleno) ÷ partidas jugadas' },
                { by: 'strikes', icon: '🎳', label: 'Plenos', hint: 'Nº de plenos', unit: 'plenos',
                  note: 'Ordenado por el número total de plenos que ha hecho cada uno en la sala.' },
                { by: 'spares', icon: '🔲', label: 'Semiplenos', hint: 'Nº de semiplenos', unit: 'semiplenos',
                  note: 'Ordenado por el número total de semiplenos que ha hecho cada uno en la sala.' },
                { by: 'wins', icon: '🏆', label: 'Victorias', hint: 'Partidas ganadas', unit: 'victorias',
                  note: 'Gana quien hace más puntos + 5 por semipleno + 10 por pleno en la partida. No cuentan las partidas de un solo jugador.' },
            ],
            currentTop() { return this.tops.find(t => t.by === this.topBy); },
            topValue(entry) {
                if (!entry.games_played) return '–';
                if (this.topBy === 'average') return entry.average.toFixed(1);
                return { strikes: entry.total_strikes, spares: entry.total_spares, wins: entry.wins }[this.topBy];
            },
            async selectTop(by) {
                this.topBy = by;
                await this.loadLeaderboard();
            },
            games: [],
            currentUserId: null,
            colorFor(userId) {
                const ids = this.members.map(m => m.user_id).sort((a, b) => a - b);
                const i = ids.indexOf(userId);
                return PLAYER_COLORS[(i < 0 ? userId : i) % PLAYER_COLORS.length];
            },
            avatarStyle(userId) {
                const c = this.colorFor(userId);
                return `background:${c}22;border:1px solid ${c}55;color:${c}`;
            },
            myRole: 'VIEWER',
            members: [],
            showInviteModal: false,
            showReminderModal: false,
            memberMenu: null,
            roleOf(userId) { const m = this.members.find(m => m.user_id === userId); return m ? m.role : null; },
            reminder: { weekday: null, time: null },
            // ---------- próxima partida ----------
            nextGame: null,
            showScheduleModal: false,
            scheduleDone: false,
            scheduling: false,
            scheduleError: '',
            scheduleForm: { date: '', time: '20:00', place: '', note: '' },
            now: Date.now(),
            canEdit() { return this.myRole === 'OWNER' || this.myRole === 'EDITOR'; },
            // ---------- ayudas para las pantallas de cada estilo ----------
            get leader() { const e = this.leaderboard[0]; return e && e.rank ? e : null; },
            get rest() { return this.leader ? this.leaderboard.slice(1) : this.leaderboard; },
            valueEs(entry) { const v = this.topValue(entry); return typeof v === 'string' ? v.replace('.', ',') : v; },
            unitFor() { return this.currentTop().unit || 'de media'; },
            metaFor(entry, short) {
                if (!entry.games_played) return 'Aún no ha jugado';
                const bits = [];
                if (entry.nickname) bits.push(entry.nickname);
                if (this.topBy === 'strikes') bits.push(entry.games_played + (entry.games_played === 1 ? ' partida' : ' partidas'));
                else if (short) bits.push(entry.total_strikes + ' plenos');
                else bits.push(entry.total_strikes + ' plenos, ' + entry.total_spares + ' semiplenos');
                return bits.join(' · ');
            },
            pct300(entry) { return Math.max(0, Math.min(100, (entry.average || 0) / 300 * 100)); },
            daysLeft(iso) {
                const d = new Date(iso), t = new Date(this.now);
                return Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(t.getFullYear(), t.getMonth(), t.getDate())) / 86400000);
            },
            daysBig(iso) { const n = this.daysLeft(iso); return n <= 0 ? '¡Hoy!' : String(n); },
            daysWord(iso) { const n = this.daysLeft(iso); return n <= 0 ? '' : (n === 1 ? 'día' : 'días'); },
            tickerText() {
                const parts = [];
                if (this.nextGame) parts.push('Próxima partida: ' + this.whenLabel(this.nextGame.starts_at).toLowerCase() + (this.nextGame.place ? ' en ' + this.nextGame.place : ''));
                if (this.leader) parts.push(this.leader.username + ' lidera con ' + this.valueEs(this.leader));
                return parts.join('   ·   ');
            },
            myAch: null,
            achLevel() { return this.myAch ? 1 + Math.floor(this.myAch.unlocked / 4) : 1; },
            async loadMyAch() {
                try {
                    const res = await fetch('/api/users/me/achievements', { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                    if (res.ok) { const d = await res.json(); this.myAch = { unlocked: d.unlocked, total: d.total }; }
                } catch (e) { console.error(e); }
            },
            dayKey(d) { return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; },
            hhmm(d) { return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; },
            dayOptions() {
                const out = [], base = new Date();
                for (let i = 0; i < 14; i++) {
                    const d = new Date(base.getFullYear(), base.getMonth(), base.getDate() + i);
                    const top = i === 0 ? 'Hoy' : i === 1 ? 'Mañ.' : d.toLocaleDateString('es-ES', { weekday: 'short' }).replace('.', '');
                    out.push({ value: this.dayKey(d), top, day: d.getDate() });
                }
                return out;
            },
            dateParts(iso) {
                const d = new Date(iso);
                return { day: d.getDate(), month: d.toLocaleDateString('es-ES', { month: 'short' }).replace('.', ''),
                         weekday: d.toLocaleDateString('es-ES', { weekday: 'short' }).replace('.', '') };
            },
            whenLabel(iso) {
                const d = new Date(iso), today = new Date();
                const days = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(today.getFullYear(), today.getMonth(), today.getDate())) / 86400000);
                let day;
                if (days === 0) day = 'Hoy';
                else if (days === 1) day = 'Mañana';
                else if (days > 1 && days < 7) day = d.toLocaleDateString('es-ES', { weekday: 'long' });
                else day = d.toLocaleDateString('es-ES', { weekday: 'long', day: 'numeric', month: 'long' });
                return day.charAt(0).toUpperCase() + day.slice(1) + ' a las ' + this.hhmm(d);
            },
            startsSoon(iso) { const ms = new Date(iso) - this.now; return ms < 3 * 3600000; },
            countdown(iso) {
                const ms = new Date(iso) - this.now;
                if (ms <= 0) return '🎳 ¡Ya ha empezado!';
                const min = Math.round(ms / 60000);
                if (min < 60) return `Empieza en ${min} min`;
                const h = Math.floor(min / 60);
                if (h < 10) return `Dentro de ${h} h${min % 60 ? ' y ' + (min % 60) + ' min' : ''}`;
                if (h < 48) return `Dentro de ${h} horas`;
                const d = new Date(iso), t = new Date(this.now);
                const days = Math.round((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - new Date(t.getFullYear(), t.getMonth(), t.getDate())) / 86400000);
                return `Dentro de ${days} días`;
            },
            async loadNextGame() {
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/next-game`, { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                    if (res.ok) this.nextGame = await res.json();
                } catch (e) { console.error(e); }
            },
            openSchedule() {
                let place = '';
                try { place = localStorage.getItem('bolos-last-place') || ''; } catch (e) {}
                if (this.nextGame) {
                    const d = new Date(this.nextGame.starts_at);
                    this.scheduleForm = { date: this.dayKey(d), time: this.hhmm(d), place: this.nextGame.place || '', note: this.nextGame.note || '' };
                } else {
                    // Por defecto: el próximo día de bolos de la sala, si lo tiene; si no, hoy
                    let d = new Date();
                    if (this.reminder.weekday !== null) {
                        const target = (this.reminder.weekday + 1) % 7;     // JS: 0 = domingo
                        d = new Date(d.getFullYear(), d.getMonth(), d.getDate() + ((target - d.getDay() + 7) % 7));
                    }
                    this.scheduleForm = { date: this.dayKey(d), time: this.reminder.time || '20:00', place, note: '' };
                }
                this.scheduleError = '';
                this.scheduleDone = false;
                this.showScheduleModal = true;
            },
            async saveSchedule() {
                const starts = new Date(`${this.scheduleForm.date}T${this.scheduleForm.time}`);
                if (isNaN(starts)) { this.scheduleError = 'Elige día y hora.'; return; }
                if (starts <= new Date()) { this.scheduleError = 'Esa hora ya ha pasado.'; return; }
                this.scheduling = true;
                this.scheduleError = '';
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/next-game`, {
                        method: 'PUT', headers: { 'Authorization': `Bearer ${getAuthToken()}`, 'Content-Type': 'application/json' },
                        body: JSON.stringify({ starts_at: starts.toISOString(), place: this.scheduleForm.place, note: this.scheduleForm.note })
                    });
                    const data = await res.json();
                    if (!res.ok) {
                        this.scheduleError = (Array.isArray(data.detail) ? data.detail.map(d => String(d.msg).replace(/^Value error, /, '')).join('. ') : data.detail) || 'No se ha podido guardar';
                        return;
                    }
                    this.nextGame = data;
                    this.now = Date.now();
                    try { if (data.place) localStorage.setItem('bolos-last-place', data.place); } catch (e) {}
                    this.scheduleDone = true;
                } catch (e) {
                    this.scheduleError = 'Error de conexión';
                } finally {
                    this.scheduling = false;
                }
            },
            async cancelNextGame() {
                if (!confirm('¿Cancelar la partida? Se avisará a los de la sala.')) return;
                const res = await fetch(`/api/rooms/${this.roomId}/next-game`, { method: 'DELETE', headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                if (res.ok || res.status === 404) this.nextGame = null;
            },
            whatsappText() {
                const g = this.nextGame;
                let text = `🎳 *Bolos ${this.whenLabel(g.starts_at).toLowerCase()}*`;
                if (g.place) text += `\n📍 ${g.place}`;
                if (g.note) text += `\n📝 ${g.note}`;
                text += `\n\nLo tenéis en BolosManager: ${location.origin}/rooms/${this.roomId}`;
                return text;
            },
            shareWhatsApp() {
                if (!this.nextGame) return;
                const text = encodeURIComponent(this.whatsappText());
                // En el móvil se abre la app de WhatsApp para elegir el grupo; en el ordenador, WhatsApp Web
                if (/Android|iPhone|iPad|iPod/i.test(navigator.userAgent)) location.href = `whatsapp://send?text=${text}`;
                else window.open(`https://wa.me/?text=${text}`, '_blank', 'noopener');
            },
            reminderForm: { weekday: '', time: '20:00' },
            WEEKDAYS: ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo'],
            WEEKDAYS_PL: ['lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábados', 'domingos'],
            async loadReminder() {
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/reminder`, { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                    if (res.ok) this.reminder = await res.json();
                } catch (e) { console.error(e); }
            },
            openReminder() {
                this.reminderForm = { weekday: this.reminder.weekday === null ? '' : String(this.reminder.weekday), time: this.reminder.time || '20:00' };
                this.showReminderModal = true;
            },
            async saveReminder() {
                const body = this.reminderForm.weekday === '' ? { weekday: null, time: null }
                    : { weekday: +this.reminderForm.weekday, time: this.reminderForm.time };
                const res = await fetch(`/api/rooms/${this.roomId}/reminder`, {
                    method: 'PUT', headers: { 'Authorization': `Bearer ${getAuthToken()}`, 'Content-Type': 'application/json' },
                    body: JSON.stringify(body)
                });
                if (res.ok) { this.reminder = await res.json(); this.showReminderModal = false; }
                else { const d = await res.json(); alert(d.detail || 'No se ha podido guardar'); }
            },
            inviteUsername: '',
            inviting: false,
            inviteError: '',
            inviteResults: [],
            inviteSearching: false,
            // Sugerencias mientras escribes, sin los que ya están en la sala
            inviteSearch() {
                const q = this.inviteUsername.trim();
                clearTimeout(this._inviteT);
                this.inviteError = '';
                if (q.replace(/^@/, '').length < 2) { this.inviteResults = []; this.inviteSearching = false; return; }
                this.inviteSearching = true;
                this._inviteT = setTimeout(async () => {
                    try {
                        const res = await fetch('/api/users/search?q=' + encodeURIComponent(q), { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                        const inRoom = new Set(this.members.map(m => m.user_id));
                        if (res.ok && q === this.inviteUsername.trim()) this.inviteResults = (await res.json()).filter(u => !inRoom.has(u.id));
                    } catch (e) { this.inviteResults = []; }
                    this.inviteSearching = false;
                }, 250);
            },
            pickInvite(u) { this.inviteUsername = u.username; this.inviteResults = []; this.inviteUser(); },
            closeInvite() { this.showInviteModal = false; this.inviteUsername = ''; this.inviteResults = []; this.inviteError = ''; },
            roomName: 'Cargando...',
            async init() {
                checkAuth();
                await this.loadRoom();
                this.loadReminder();
                this.loadNextGame();
                if (window.BC && BC.theme === 'recreativa') this.loadMyAch();
                setInterval(() => { this.now = Date.now(); }, 30000);
                await this.loadMe();
                await this.loadMembers();
                await this.loadLeaderboard();
                await this.loadGames();
            },
            async loadRoom() {
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}`, { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                    if (res.ok) {
                        const data = await res.json();
                        this.roomName = data.name;
                    } else if (res.status === 401) {
                        logout();
                    }
                } catch (e) { console.error(e); }
            },
            async loadMe() {
                try {
                    const res = await fetch('/api/users/me', { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                    if (res.ok) {
                        const data = await res.json();
                        this.currentUserId = data.id;
                    }
                } catch (e) { console.error(e); }
            },
            async loadMembers() {
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/members`, { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                    if (res.ok) {
                        this.members = await res.json();
                        const me = this.members.find(m => m.user_id === this.currentUserId);
                        if (me) this.myRole = me.role;
                    }
                } catch (e) { console.error(e); }
            },
            getRoleName(userId) {
                const m = this.members.find(m => m.user_id === userId);
                if (!m) return '';
                const labels = { 'OWNER': 'Propietario', 'EDITOR': 'Editor', 'VIEWER': 'Lector' };
                return labels[m.role] || m.role;
            },
            async changeRole(userId, newRole) {
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/members/${userId}`, {
                        method: 'PATCH',
                        headers: { 'Authorization': `Bearer ${getAuthToken()}`, 'Content-Type': 'application/json' },
                        body: JSON.stringify({ role: newRole })
                    });
                    if (res.ok) {
                        await this.loadMembers();
                    } else {
                        const err = await res.json();
                        alert(err.detail || 'Error al cambiar rol');
                    }
                } catch (e) { console.error(e); }
            },
            async loadLeaderboard() {
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/leaderboard?by=${this.topBy}`, {
                        headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                    });
                    if (res.status === 401) logout();
                    if (res.ok) {
                        this.leaderboard = await res.json();
                    }
                } catch (e) {
                    console.error(e);
                }
            },
            async loadGames() {
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/games`, {
                        headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                    });
                    if (res.ok) {
                        let data = await res.json();
                        data.forEach(game => {
                            game.expanded = false;
                            // Clasificación de la partida con el mismo criterio que el ranking de la sala
                            game.scores = BowlingStats.gameRanking(game);
                            game.winner = game.scores[0];
                            // A game is detailed if AT LEAST ONE score has frames_data
                            game.isDetailed = game.scores.some(sc => sc.frames_data && sc.frames_data.length > 0);
                        });
                        this.games = data;
                    }
                } catch (e) {
                    console.error(e);
                }
            },
            async inviteUser() {
                this.inviting = true;
                this.inviteError = '';
                try {
                    const res = await fetch(`/api/rooms/${this.roomId}/members`, {
                        method: 'POST',
                        headers: {
                            'Content-Type': 'application/json',
                            'Authorization': `Bearer ${getAuthToken()}`
                        },
                        body: JSON.stringify({ username: this.inviteUsername })
                    });

                    if (res.ok) {
                        this.closeInvite();
                        await this.loadMembers();
                        await this.loadLeaderboard(); // Recargar para ver al nuevo miembro con 0 puntos
                    } else {
                        const data = await res.json();
                        this.inviteError = (Array.isArray(data.detail) ? data.detail.map(d => String(d.msg).replace(/^Value error, /, '')).join('. ') : data.detail) || 'Error al añadir';
                    }
                } catch (e) {
                    this.inviteError = 'Error de conexión';
                } finally {
                    this.inviting = false;
                }
            }
        }
    }
