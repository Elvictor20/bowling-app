const test = require('node:test');
const assert = require('node:assert');
const { BL } = require('../../app/static/js/pages/billar.js');

const p = (id, username) => ({ id, username, full_name: username.toUpperCase() });
const duel = (a, b, wa, wb, draws = 0) => ({ team_a: a, team_b: b, wins_a: wa, wins_b: wb, draws, games_played: wa + wb + draws });
const vic = p(1, 'vic'), dan = p(2, 'dani'), lau = p(3, 'laura'), mar = p(4, 'mario');

test('uno contra uno: el padre', () => {
    assert.strictEqual(BL.verdict(duel([vic], [dan], 3, 2)), 'vic es el padre de dani');
    assert.strictEqual(BL.verdict(duel([vic], [dan], 1, 4)), 'dani es el padre de vic');
    assert.strictEqual(BL.verdict(duel([vic], [dan], 2, 2, 1)), 'Empate: aquí nadie es el padre de nadie');
    assert.strictEqual(BL.verdict(duel([vic], [dan], 0, 0)), 'Todavía no se ha jugado ninguna partida');
});

test('por equipos: quién va ganando y por cuánto', () => {
    assert.strictEqual(BL.verdict(duel([vic, dan], [lau, mar], 5, 2)), 'vic y dani van ganando por 3');
    assert.strictEqual(BL.verdict(duel([vic], [lau, mar], 1, 2)), 'laura y mario van ganando por 1');
    assert.strictEqual(BL.verdict(duel([vic, dan], [lau], 1, 2)), 'laura va ganando por 1');
    assert.strictEqual(BL.verdict(duel([vic, dan], [lau, mar], 2, 2)), 'Van empatados');
});

test('título, nombres y motivo de cada partida', () => {
    const d = duel([vic, dan, lau], [mar], 0, 0);
    assert.strictEqual(BL.names(d.team_a), 'vic, dani y laura');
    assert.strictEqual(BL.title(d), 'vic, dani y laura vs mario');
    assert.strictEqual(BL.title({ ...d, name: 'El pique' }), 'El pique');
    assert.strictEqual(BL.gameTitle(d, { result: 'B' }), 'Gana mario');
    assert.strictEqual(BL.gameReason(d, { result: 'B', reason: 'BLACK' }), 'vic, dani y laura metieron la negra antes de tiempo');
    assert.strictEqual(BL.gameReason(d, { result: 'A', reason: 'BLACK' }), 'mario metió la negra antes de tiempo');
    assert.strictEqual(BL.gameReason(d, { result: 'A', reason: 'ALL' }), 'Metieron todas y la negra');
    assert.strictEqual(BL.gameReason(d, { result: 'B', reason: 'ALL' }), 'Metió todas y la negra');
    assert.strictEqual(BL.gameTitle(d, { result: 'DRAW' }), 'Empate');
});

test('fechas: hoy, ayer y días anteriores', () => {
    const now = new Date(); now.setHours(20, 30, 0, 0);
    assert.strictEqual(BL.when(now.toISOString()), 'Hoy · 20:30');
    const y = new Date(now); y.setDate(y.getDate() - 1);
    assert.strictEqual(BL.when(y.toISOString()), 'Ayer · 20:30');
    const old = new Date(now); old.setDate(old.getDate() - 10);
    assert.match(BL.when(old.toISOString()), /^(dom|lun|mar|mié|jue|vie|sáb) \d{1,2} [a-z]{3}( \d{4})? · 20:30$/);
});

test('los nombres del duelo llevan al perfil de cada uno', () => {
    assert.strictEqual(BL.links([vic, dan]), '<a class="bc-plink" href="/players/1">vic</a> y <a class="bc-plink" href="/players/2">dani</a>');
    assert.strictEqual(BL.links([p(9, '<b>x')]), '<a class="bc-plink" href="/players/9">&lt;b&gt;x</a>');
});
