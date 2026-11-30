// Perfil (la misma lógica para todos los estilos)
// Sin userId es tu perfil; con userId, el de otro jugador (solo lectura)
function profileData(userId) {
    return {
        userId: userId || null,
        isMe: !userId,
        get achHref() { return this.isMe ? '/profile/achievements' : `/players/${this.userId}/achievements`; },
        loading: true,
        user: null,
        ach: null,
        pushConfig: null,
        pushSettings: null,
        pushState: null,
        pushBusy: false,
        pushMsg: '',
        pushMsgOk: true,
        async loadPush() {
            try {
                this.pushConfig = await (await fetch('/api/push/config')).json();
                if (!this.pushConfig.enabled) return;
                this.pushState = window.BowlingPush ? await BowlingPush.state() : 'unsupported';
                const res = await fetch('/api/push/settings', { headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                if (res.ok) this.pushSettings = await res.json();
            } catch (e) { console.error(e); }
        },
        flashPush(msg, ok = true) {
            this.pushMsg = msg; this.pushMsgOk = ok;
            setTimeout(() => { if (this.pushMsg === msg) this.pushMsg = ''; }, 6000);
        },
        enablePush() {
            // Sin esperas antes de pedir permiso: iOS solo lo permite justo al tocar el botón
            this.pushBusy = true;
            BowlingPush.enable(this.pushConfig.public_key)
                .then(() => { this.flashPush('Listo: te llegarán los avisos a este dispositivo.'); return this.loadPush(); })
                .catch(e => {
                    if (e.message === 'denied') this.pushState = 'denied';
                    else if (e.message !== 'dismissed') this.flashPush(e.message || 'No se han podido activar', false);
                })
                .finally(() => { this.pushBusy = false; });
        },
        async disablePush() {
            this.pushBusy = true;
            try { await BowlingPush.disable(); this.flashPush('Notificaciones desactivadas en este dispositivo.'); await this.loadPush(); }
            catch (e) { this.flashPush('No se han podido desactivar', false); }
            finally { this.pushBusy = false; }
        },
        async testPush() {
            this.pushBusy = true;
            try {
                const res = await fetch('/api/push/test', { method: 'POST', headers: { 'Authorization': `Bearer ${getAuthToken()}` } });
                const data = await res.json();
                if (!res.ok) throw new Error(data.detail || 'No se ha podido enviar');
                this.flashPush(data.sent ? 'Enviada. Debería llegarte en unos segundos.' : 'No se ha podido entregar. Prueba a desactivar y activar de nuevo.', !!data.sent);
            } catch (e) { this.flashPush(e.message, false); }
            finally { this.pushBusy = false; }
        },
        async togglePushType(t, value) {
            t.enabled = value;
            const res = await fetch('/api/push/settings', {
                method: 'PUT', headers: { 'Authorization': `Bearer ${getAuthToken()}`, 'Content-Type': 'application/json' },
                body: JSON.stringify({ [t.id]: value })
            });
            if (!res.ok) { t.enabled = !value; this.flashPush('No se ha podido guardar', false); }
        },
        recentAchievements() {
            if (!this.ach) return [];
            return this.ach.achievements.filter(a => a.unlocked).sort((x, y) => (x.unlocked_at < y.unlocked_at ? 1 : -1)).slice(0, 5);
        },
        editing: false,
        saving: false,
        error: '',
        saved: '',
        form: {},
        resetSending: false,
        resetOk: false,
        resetMsg: '',
        fields: [
            { key: 'full_name', label: 'Nombre', type: 'text', required: true, autocomplete: 'name' },
            { key: 'username', label: 'Usuario', type: 'text', required: true, autocomplete: 'username', prefix: '@',
              hint: 'Es lo que ven los demás y con lo que te invitan a salas y duelos. Letras, números, punto, guion o guion bajo.' },
            { key: 'email', label: 'Correo', type: 'email', required: true, autocomplete: 'email' },
            { key: 'phone_number', label: 'Teléfono', type: 'tel', required: false, autocomplete: 'tel' },
        ],
        errorText(data, fallback) {
            if (Array.isArray(data.detail)) return data.detail.map(d => String(d.msg).replace(/^Value error, /, '')).join('. ');
            return data.detail || fallback;
        },
        startEdit() {
            this.form = {
                full_name: this.user.full_name, username: this.user.username,
                email: this.user.email, phone_number: this.user.phone_number || '', current_password: ''
            };
            this.error = '';
            this.saved = '';
            this.editing = true;
        },
        emailChanged() {
            return this.editing && this.form.email && this.form.email.trim() !== this.user.email;
        },
        async save() {
            this.saving = true;
            this.error = '';
            const body = {
                full_name: this.form.full_name, username: this.form.username,
                phone_number: this.form.phone_number, email: this.form.email.trim()
            };
            if (this.emailChanged()) body.current_password = this.form.current_password;
            try {
                const res = await fetch('/api/users/me', {
                    method: 'PATCH',
                    headers: { 'Authorization': `Bearer ${getAuthToken()}`, 'Content-Type': 'application/json' },
                    body: JSON.stringify(body)
                });
                const data = await res.json();
                if (res.status === 401) logout();
                if (!res.ok) throw new Error(this.errorText(data, 'No se han podido guardar los cambios'));
                localStorage.setItem('token', data.access_token);
                Object.assign(this.user, {
                    full_name: data.full_name, username: data.username,
                    email: data.email, phone_number: data.phone_number
                });
                this.editing = false;
                this.saved = 'Cambios guardados';
                setTimeout(() => this.saved = '', 3000);
            } catch (e) {
                this.error = e.message;
            } finally {
                this.saving = false;
            }
        },
        async requestPasswordReset() {
            this.resetSending = true;
            this.resetMsg = '';
            try {
                const res = await fetch('/api/users/me/password-reset', {
                    method: 'POST',
                    headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                });
                const data = await res.json();
                if (res.status === 401) logout();
                if (!res.ok) throw new Error(this.errorText(data, 'No se ha podido enviar el enlace'));
                this.resetOk = true;
                this.resetMsg = data.message;
            } catch (e) {
                this.resetMsg = e.message;
            } finally {
                this.resetSending = false;
            }
        },
        notFound: '',
        async loadPlayer() {
            const h = { headers: { 'Authorization': `Bearer ${getAuthToken()}` } };
            try {
                const [res, ach] = await Promise.all([fetch(`/api/users/${this.userId}`, h), fetch(`/api/users/${this.userId}/achievements`, h)]);
                if (res.status === 401) return logout();
                if (!res.ok) throw new Error('Ese jugador no existe');
                this.user = await res.json();
                // Si es tu propia ficha, mejor tu perfil completo
                try { if (this.user.username === JSON.parse(localStorage.getItem('bcMe') || '{}').username) return location.replace('/profile'); } catch (e) {}
                if (ach.ok) this.ach = await ach.json();
                document.title = this.user.username + ' · BowlingClub';
            } catch (e) {
                this.notFound = e.message;
            } finally {
                this.loading = false;
            }
        },
        async init() {
            checkAuth();
            if (!this.isMe) return this.loadPlayer();
            try {
                const res = await fetch('/api/users/me', {
                    headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                });
                if (!res.ok) {
                    if(res.status === 401) logout();
                    throw new Error('Error cargando perfil');
                }
                this.user = await res.json();
                const ach = await fetch('/api/users/me/achievements', {
                    headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                });
                if (ach.ok) this.ach = await ach.json();
                this.loadPush();
            } catch (e) {
                console.error(e);
            } finally {
                this.loading = false;
            }
        }
    }
}
