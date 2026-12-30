// SPDX-License-Identifier: MIT
// The arithmetic that the unit's JavaScript engine, V8 3.15.2, gets wrong once it has compiled a function that runs often: Math.sin, cos, tan, log and pow, and % on
// a number with a fraction or of more than 32 bits. Enzo-Amorim/sensus-apps (nearby/README.md) found that in an ARM emulator; nobody has seen it in a car.
// Here it is made of what is right there: + - * /, floor, round and sqrt. tests/run.py refuses the others in every file of this folder.
.pragma library

// Of an angle in radians, to a ten-millionth
function sine(angle) {
    var turns = angle / (2 * Math.PI), a, s
    turns -= Math.round(turns)
    a = 2 * Math.PI * (turns > 0.25 ? 0.5 - turns : turns < -0.25 ? -0.5 - turns : turns)       // the angle with the same sine that is at most a quarter turn from 0
    s = a * a
    return a * (1 - s / 6 * (1 - s / 20 * (1 - s / 42 * (1 - s / 72 * (1 - s / 110)))))
}
function cosine(angle) { return sine(angle + Math.PI / 2) }

// For a base and an exponent from 0 up: a square root for each binary place of the exponent, to a millionth of it
function power(base, exponent) {
    var places = exponent - Math.floor(exponent), root = base, made = 1, i
    for (i = Math.floor(exponent); i > 0; i--) made *= base
    for (i = 0; i < 20; i++) { root = Math.sqrt(root); places *= 2; if (places >= 1) { made *= root; places -= 1 } }
    return made
}

// What a division leaves, from 0 up to the divisor also for a number below 0
function rest(n, divisor) { var left = n - Math.floor(n / divisor) * divisor; return left < 0 ? left + divisor : left }
