// Apuntar una partida (la misma lógica para todos los estilos)
function gameForm(roomId) {
    return {
        roomId: roomId,
        inputMode: 'fast', // 'fast' or 'detailed'
        members: [],
        selectedUserId: '',
        gameScores: [], 
        saving: false,
        errorMsg: '',
        
        async init() {
            checkAuth();
            await this.loadMembers();
        },
        async loadMembers() {
            try {
                const res = await fetch(`/api/rooms/${this.roomId}/members`, {
                    headers: { 'Authorization': `Bearer ${getAuthToken()}` }
                });
                if (res.status === 401) logout();
                if (res.ok) {
                    this.members = await res.json();
                }
            } catch (e) {
                console.error(e);
            }
        },
        get availableMembers() {
            const usedIds = this.gameScores.map(g => g.user_id);
            return this.members.filter(m => !usedIds.includes(m.user.id));
        },
        addPlayerRow() {
            const member = this.members.find(m => m.user.id == this.selectedUserId);
            if (member) {
                let frames = [];
                for(let i=0; i<10; i++) {
                    frames.push({roll1: '', roll2: '', roll3: '', score: null});
                }
                this.gameScores.push({
                    user_id: member.user.id,
                    name: member.user.full_name,
                    nickname: '',
                    score: 0,
                    strikes: 0,
                    spares: 0,
                    frames: frames,
                    finalScore: 0,
                    detailedStrikes: 0,
                    detailedSpares: 0
                });
                this.selectedUserId = '';
            }
        },
        removePlayerRow(index) {
            this.gameScores.splice(index, 1);
        },
        parseRoll(val) {
            if (!val) return null;
            val = val.toString().toUpperCase();
            if (val === 'X') return 10;
            if (val === '-') return 0;
            if (val === '/') return 'spare';
            let num = parseInt(val);
            if (!isNaN(num) && num >= 0 && num <= 9) return num;
            return null; 
        },
        updateScore(playerIndex) {
            let player = this.gameScores[playerIndex];
            let runningTotal = 0;
            let strikes = 0;
            let spares = 0;
            
            let allRolls = [];
            for (let i = 0; i < 9; i++) {
                let f = player.frames[i];
                let r1 = this.parseRoll(f.roll1);
                if (r1 !== null) {
                    allRolls.push(r1);
                    if (r1 === 10) {
                        strikes++;
                        f.roll2 = ''; 
                    } else {
                        let r2 = this.parseRoll(f.roll2);
                        if (r2 !== null) {
                            allRolls.push(r2);
                            if (r2 === 'spare') spares++;
                        }
                    }
                }
            }
            let f10 = player.frames[9];
            let r10_1 = this.parseRoll(f10.roll1);
            let r10_2 = this.parseRoll(f10.roll2);
            let r10_3 = this.parseRoll(f10.roll3);
            if (r10_1 !== null) {
                allRolls.push(r10_1);
                if (r10_1 === 10) strikes++;
            }
            if (r10_2 !== null) {
                allRolls.push(r10_2);
                if (r10_2 === 10) strikes++;
                else if (r10_2 === 'spare') spares++;
            }
            if (r10_3 !== null) {
                allRolls.push(r10_3);
                if (r10_3 === 10) strikes++;
                else if (r10_3 === 'spare') spares++;
            }

            let rollIndex = 0;
            for (let i = 0; i < 9; i++) {
                let frame = player.frames[i];
                frame.score = null;
                
                let r1 = this.parseRoll(frame.roll1);
                if (r1 === null) continue; 
                
                if (r1 === 10) { 
                    if (rollIndex + 2 < allRolls.length) {
                        let next1 = allRolls[rollIndex + 1];
                        let next2 = allRolls[rollIndex + 2];
                        let bonus = 0;
                        if (next2 === 'spare') {
                            bonus = 10;
                        } else {
                            bonus = (next1 === 10 ? 10 : next1) + (next2 === 10 ? 10 : next2);
                        }
                        runningTotal += 10 + bonus;
                        frame.score = runningTotal;
                    }
                    rollIndex += 1;
                } else { 
                    let r2 = this.parseRoll(frame.roll2);
                    if (r2 === null) continue;
                    
                    if (r2 === 'spare') {
                        if (rollIndex + 2 < allRolls.length) {
                            let next1 = allRolls[rollIndex + 2];
                            runningTotal += 10 + (next1 === 10 ? 10 : next1);
                            frame.score = runningTotal;
                        }
                    } else {
                        runningTotal += r1 + r2;
                        frame.score = runningTotal;
                    }
                    rollIndex += 2;
                }
            }
            
            f10.score = null;
            if (r10_1 !== null && r10_2 !== null) {
                let val1 = (r10_1 === 10) ? 10 : r10_1;
                let val2 = (r10_2 === 10) ? 10 : (r10_2 === 'spare' ? (10 - val1) : r10_2);
                
                if (r10_1 === 10 || r10_2 === 'spare') {
                    if (r10_3 !== null) {
                        let val3 = (r10_3 === 10) ? 10 : (r10_3 === 'spare' ? (10 - val2) : r10_3);
                        runningTotal += val1 + val2 + val3;
                        f10.score = runningTotal;
                    }
                } else {
                    runningTotal += val1 + val2;
                    f10.score = runningTotal;
                }
            }
            
            player.finalScore = runningTotal;
            player.detailedStrikes = strikes;
            player.detailedSpares = spares;
        },
        async saveGame() {
            this.errorMsg = '';
            
            if (this.gameScores.length === 0) return;

            this.saving = true;
            
            const payload = {
                scores: this.gameScores.map(player => {
                    if (this.inputMode === 'fast') {
                        return {
                            user_id: player.user_id,
                            score: parseInt(player.score) || 0,
                            strikes: parseInt(player.strikes) || 0,
                            spares: parseInt(player.spares) || 0,
                            nickname: player.nickname.trim() || null,
                            frames_data: null
                        };
                    } else {
                        return {
                            user_id: player.user_id,
                            score: player.finalScore || 0,
                            strikes: player.detailedStrikes || 0,
                            spares: player.detailedSpares || 0,
                            nickname: player.nickname.trim() || null,
                            frames_data: player.frames.map(f => ({
                                roll1: f.roll1 ? f.roll1.toUpperCase() : '',
                                roll2: f.roll2 ? f.roll2.toUpperCase() : '',
                                roll3: f.roll3 ? f.roll3.toUpperCase() : '',
                                score: f.score
                            }))
                        };
                    }
                })
            };

            // Validation
            for (let sc of payload.scores) {
                if (sc.score < 0 || sc.score > 300) {
                    this.errorMsg = `Error: La puntuación debe estar entre 0 y 300.`;
                    this.saving = false;
                    return;
                }
            }

            try {
                const res = await fetch(`/api/rooms/${this.roomId}/games`, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'Authorization': `Bearer ${getAuthToken()}`
                    },
                    body: JSON.stringify(payload)
                });
                
                if (res.ok) {
                    // Los logros conseguidos se enseñan al volver a la sala
                    const saved = await res.json();
                    const unlocked = saved.new_achievements || [];
                    window.__pendingAchToasts = unlocked;
                    try { sessionStorage.setItem('pendingAchToasts', JSON.stringify(unlocked)); } catch (e) { /* sin sessionStorage */ }
                    window.location.href = `/rooms/${this.roomId}`;
                } else {
                    const data = await res.json();
                    this.errorMsg = (Array.isArray(data.detail) ? data.detail.map(d => String(d.msg).replace(/^Value error, /, '')).join('. ') : data.detail) || 'Error al guardar la partida';
                }
            } catch (e) {
                this.errorMsg = 'Error de conexión';
            } finally {
                this.saving = false;
            }
        }
    }
}
