// Entrar, registrarse y recuperar la contraseña (la misma lógica para todos los estilos)
function apiError(data, fallback) {
    return (Array.isArray(data.detail) ? data.detail.map(d => String(d.msg).replace(/^Value error, /, '')).join('. ') : data.detail) || fallback;
}

function loginForm() {
    return {
        username: '', password: '', error: '', loading: false,
        async submit() {
            this.loading = true;
            this.error = '';
            const formData = new URLSearchParams();
            formData.append('username', this.username);
            formData.append('password', this.password);
            try {
                const res = await fetch('/api/auth/login', {
                    method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: formData.toString()
                });
                if (!res.ok) throw new Error('Correo o contraseña incorrectos');
                const data = await res.json();
                localStorage.setItem('token', data.access_token);
                localStorage.removeItem('pushRefreshedAt');   // vuelve a vincular las notificaciones a esta cuenta
                localStorage.removeItem('bcMe');
                await loadAccountTheme(data.access_token);
                window.location.href = '/rooms';
            } catch (e) {
                this.error = e.message;
            } finally {
                this.loading = false;
            }
        }
    };
}

function registerForm() {
    return {
        form: { email: '', username: '', password: '', full_name: '', phone_number: '' },
        error: '', success: '', loading: false,
        async submit() {
            this.loading = true;
            this.error = '';
            try {
                const res = await fetch('/api/auth/register', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(this.form)
                });
                const data = await res.json();
                if (!res.ok) throw new Error(apiError(data, 'No se ha podido crear la cuenta'));
                this.success = 'Cuenta creada. Ya puedes entrar.';
                setTimeout(() => { window.location.href = '/'; }, 1500);
            } catch (e) {
                this.error = e.message;
            } finally {
                this.loading = false;
            }
        }
    };
}

function forgotForm() {
    return {
        email: '', error: '', success: '', loading: false,
        async submit() {
            this.loading = true;
            this.error = '';
            this.success = '';
            try {
                const res = await fetch('/api/auth/forgot-password', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email: this.email })
                });
                const data = await res.json();
                if (!res.ok) throw new Error(apiError(data, 'No se ha podido enviar el enlace'));
                this.success = data.message || 'Si el correo está registrado, recibirás un enlace.';
            } catch (e) {
                this.error = e.message;
            } finally {
                this.loading = false;
            }
        }
    };
}

function resetForm() {
    return {
        token: new URLSearchParams(window.location.search).get('token'),
        new_password: '', confirm_password: '', error: '', success: '', loading: false,
        async submit() {
            if (!this.token) { this.error = 'No se encontró el token de recuperación.'; return; }
            if (this.new_password !== this.confirm_password) { this.error = 'Las contraseñas no coinciden.'; return; }
            this.loading = true;
            this.error = '';
            this.success = '';
            try {
                const res = await fetch('/api/auth/reset-password', {
                    method: 'POST', headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({ token: this.token, new_password: this.new_password })
                });
                const data = await res.json();
                if (!res.ok) throw new Error(apiError(data, 'No se ha podido cambiar la contraseña'));
                this.success = 'Contraseña cambiada. Te llevamos a la entrada…';
                setTimeout(() => { window.location.href = '/'; }, 2000);
            } catch (e) {
                this.error = e.message;
            } finally {
                this.loading = false;
            }
        }
    };
}
