const assert = require("node:assert/strict");
const fs = require("node:fs");
const { CPU, avrInstruction } = require(require("node:path").resolve(process.argv[2]));

// ATtiny85 data-space addresses. Model the peripherals used by this firmware.
const PINB = 0x36;
const PORTB = 0x38;
const TIFR = 0x58;
const TCCR0B = 0x53;
const ADCL = 0x24;
const ADCSRA = 0x26;
const TIMER_MATCH = 0x10;
const ADC_START = 0x40;

function flash(path) {
  const bytes = new Uint8Array(8192).fill(0xff);
  let base = 0;
  let eof = false;
  for (const line of fs.readFileSync(path, "utf8").trim().split(/\r?\n/)) {
    assert.match(line, /^:(?:[\da-f]{2})+$/i);
    const record = Buffer.from(line.slice(1), "hex");
    const length = record[0];
    assert.equal(record.length, length + 5);
    assert.equal(record.reduce((sum, byte) => sum + byte, 0) & 255, 0);
    const address = record.readUInt16BE(1);
    switch (record[3]) {
      case 0:
        assert.ok(base + address + length <= bytes.length, "Enregistrement hors flash ATtiny85");
        bytes.set(record.subarray(4, 4 + length), base + address);
        break;
      case 1:
        eof = true;
        break;
      case 2:
        base = record.readUInt16BE(4) * 16;
        break;
      case 4:
        base = record.readUInt16BE(4) * 65536;
        break;
      default:
        assert.fail("Type d’enregistrement HEX inattendu");
    }
  }
  assert.ok(eof, "Fin du HEX absente");
  return new Uint16Array(bytes.buffer);
}

function simulate(program, scenario) {
  const cpu = new CPU(program);
  cpu.SP = 0x25f;
  let ticks = 0;
  let nextMatch = Infinity;
  let adcDoneAt = Infinity;
  let relay = 0;
  const transitions = [];

  cpu.writeHooks[TCCR0B] = (value) => {
    assert.equal(value & 7, 2, "Diviseur du timer ATtiny85");
    nextMatch = cpu.cycles + 1000;
    return false;
  };
  cpu.readHooks[TIFR] = () => {
    while (cpu.cycles >= nextMatch) {
      nextMatch += 1000;
      ticks++;
      cpu.data[TIFR] |= TIMER_MATCH;
    }
    return cpu.data[TIFR];
  };
  cpu.writeHooks[TIFR] = (value) => {
    cpu.data[TIFR] &= ~value;
    return true;
  };
  cpu.readHooks[PINB] = () => (scenario.ant(ticks) ? 4 : 0);
  cpu.writeHooks[ADCSRA] = (value) => {
    if (value & ADC_START) adcDoneAt = cpu.cycles + 104;
    return false;
  };
  cpu.readHooks[ADCSRA] = () => {
    if (cpu.cycles >= adcDoneAt) {
      cpu.data[ADCSRA] &= ~ADC_START;
      cpu.dataView.setUint16(ADCL, scenario.adc(ticks), true);
      adcDoneAt = Infinity;
    }
    return cpu.data[ADCSRA];
  };
  cpu.writeHooks[PORTB] = (value) => {
    const next = value & 3;
    assert.notEqual(next, 3, "Les deux relais ont été commandés ensemble");
    if (relay !== next) {
      transitions.push([ticks, next]);
      relay = next;
    }
    return false;
  };

  const end = scenario.duration * 1000;
  while (cpu.cycles < end) avrInstruction(cpu);
  assert.ok(ticks >= scenario.duration - 1, "Le timer ne démarre pas ou stagne");
  return transitions;
}

const cases = [
  { name: "descente sans butée", duration: 8400, ant: () => false, adc: () => 50,
    expected: [[251, 1], [8251, 0]] },
  { name: "montée sans butée", duration: 8400, ant: () => true, adc: () => 50,
    expected: [[251, 2], [8251, 0]] },
  { name: "pic de démarrage et confirmation de butée", duration: 1300, ant: () => true,
    adc: (ms) => ms < 300 || (ms >= 400 && ms < 414) || ms >= 430 ? 51 : 50,
    expected: [[251, 2], [444, 0]] },
  { name: "inversion montée vers descente", duration: 1500, ant: (ms) => ms < 400,
    adc: (ms) => ms >= 1100 ? 51 : 50, expected: [[251, 2], [424, 0], [925, 1], [1114, 0]] },
  { name: "inversion descente vers montée", duration: 1500, ant: (ms) => ms >= 400,
    adc: (ms) => ms >= 1100 ? 51 : 50, expected: [[251, 1], [424, 0], [925, 2], [1114, 0]] },
  { name: "rebond ANT de moins de 25 ms", duration: 900, ant: (ms) => ms >= 500 && ms < 520,
    adc: (ms) => ms >= 700 ? 51 : 50, expected: [[251, 1], [714, 0]] },
];

const reference = flash(process.argv[3]);
const candidate = flash(process.argv[4]);
for (const scenario of cases) {
  const expected = simulate(reference, scenario);
  assert.deepEqual(expected, scenario.expected, `Référence Arduino · ${scenario.name}`);
  const actual = simulate(candidate, scenario);
  assert.deepEqual(actual, expected, `XC8 · ${scenario.name}`);
  console.log(`${scenario.name} : ${JSON.stringify(actual)}`);
}
