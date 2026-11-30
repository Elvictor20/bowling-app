// Pantalla «Mis salas» (la misma lógica para todos los estilos)
function roomsData() {
    return {
        rooms: [],
        loading: true,
        showModal: false,
        newRoomName: '',
        creating: false,
        async init() {
            checkAuth();
            if (new URLSearchParams(location.search).get('nueva')) {
                this.showModal = true;
                history.replaceState(null, '', '/rooms');
            }
            await this.loadRooms();
        },
        async loadRooms() {
            try {
                const res = await fetch('/api/rooms', {
                    headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                });
                if (res.status === 401) logout();
                this.rooms = await res.json();
            } catch (e) {
                console.error(e);
            } finally {
                this.loading = false;
            }
        },
        async createRoom() {
            this.creating = true;
            try {
                const res = await fetch('/api/rooms', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${getAuthToken()}`
                    },
                    body: JSON.stringify({ name: this.newRoomName })
                });
                if (res.ok) {
                    this.showModal = false;
                    this.newRoomName = '';
                    await this.loadRooms();
                }
            } catch (e) {
                console.error(e);
            } finally {
                this.creating = false;
            }
        }
    }
}
