const test = require('node:test');
const assert = require('node:assert');
const { BL } = require('../../app/static/js/pages/billar.js');

const p = (id, full_name) => ({ id, username: full_name.toLowerCase(), full_name });
const duel = (a, b, wa, wb, draws = 0) => ({ team_a: a, team_b: b, wins_a: wa, wins_b: wb, draws, games_played: wa + wb + draws });
const vic = p(1, 'Víctor'), dan = p(2, 'Dani'), lau = p(3, 'Laura'), mar = p(4, 'Mario');

test('uno contra uno: el padre', () => {
    assert.strictEqual(BL.verdict(duel([vic], [dan], 3, 2)), 'Víctor es el padre de Dani');
    assert.strictEqual(BL.verdict(duel([vic], [dan], 1, 4)), 'Dani es el padre de Víctor');
    assert.strictEqual(BL.verdict(duel([vic], [dan], 2, 2, 1)), 'Empate: aquí nadie es el padre de nadie');
    assert.strictEqual(BL.verdict(duel([vic], [dan], 0, 0)), 'Todavía no se ha jugado ninguna partida');
});

test('por equipos: quién va ganando y por cuánto', () => {
    assert.strictEqual(BL.verdict(duel([vic, dan], [lau, mar], 5, 2)), 'Víctor y Dani van ganando por 3');
    assert.strictEqual(BL.verdict(duel([vic], [lau, mar], 1, 2)), 'Laura y Mario van ganando por 1');
    assert.strictEqual(BL.verdict(duel([vic, dan], [lau], 1, 2)), 'Laura va ganando por 1');
    assert.strictEqual(BL.verdict(duel([vic, dan], [lau, mar], 2, 2)), 'Van empatados');
});

test('título, nombres y motivo de cada partida', () => {
    const d = duel([vic, dan, lau], [mar], 0, 0);
    assert.strictEqual(BL.names(d.team_a), 'Víctor, Dani y Laura');
    assert.strictEqual(BL.title(d), 'Víctor, Dani y Laura vs Mario');
    assert.strictEqual(BL.title({ ...d, name: 'El pique' }), 'El pique');
    assert.strictEqual(BL.gameTitle(d, { result: 'B' }), 'Gana Mario');
    assert.strictEqual(BL.gameReason(d, { result: 'B', reason: 'BLACK' }), 'Víctor, Dani y Laura metieron la negra antes de tiempo');
    assert.strictEqual(BL.gameReason(d, { result: 'A', reason: 'BLACK' }), 'Mario metió la negra antes de tiempo');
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
