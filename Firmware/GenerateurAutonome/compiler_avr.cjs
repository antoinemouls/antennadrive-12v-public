const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

const [directory, source, output, ...parameters] = process.argv.slice(2);
const sdk = fs.readFileSync(path.join(directory, "sdk.bin"));
assert.equal(sdk.subarray(0, 8).toString(), "PCBSDK01");
const start = 12 + sdk.readUInt32LE(8);
const index = JSON.parse(sdk.subarray(12, start));
const headers = index.filter(entry =>
  entry.path.startsWith("/sysroot/avr/include/") || entry.path.startsWith("/sysroot/gcc-include/"));
const libraries = index.filter(entry =>
  entry.path.startsWith("/sysroot/avr/lib/avr25/") || entry.path === "/sysroot/libgcc/avr25/libgcc.a" ||
  entry.path === "/sysroot/avr/lib/ldscripts/avr25.x");
const libc = "/sysroot/avr/lib/avr25";
const libgcc = "/sysroot/libgcc/avr25";

function write(module, filename, data) {
  module.FS.mkdirTree(path.posix.dirname(filename));
  module.FS.writeFile(filename, data);
}

async function run(tool, args, inputs, files, product) {
  const create = require(path.join(directory, tool + ".js"));
  const options = {
    arguments: args,
    print: console.log,
    printErr: console.error,
    preRun: [(module) => {
      for (const [filename, data] of Object.entries(inputs)) write(module, filename, data);
      for (const entry of files) {
        write(module, entry.path, sdk.subarray(start + entry.offset, start + entry.offset + entry.length));
      }
    }],
  };
  if (tool === "cc1") options.wasmBinary = fs.readFileSync(path.join(directory, "cc1.wasm"));
  const module = await create(options);
  if (process.exitCode) throw new Error(`${tool} a retourné ${process.exitCode}`);
  return module.FS.readFile(product);
}

async function compile() {
  const assembly = await run("cc1", [
    "-quiet", "-mmcu=avr25", "-std=c11", "-Os", "-Wall", "-Wextra", "-Werror",
    "-D__AVR_ATtiny85__", "-D__AVR_DEVICE_NAME__=attiny85", "-U__AVR_DEV_LIB_NAME__",
    "-nostdinc", "-isystem", "/sysroot/gcc-include", "-isystem", "/sysroot/avr/include",
    ...parameters, "-o", "/firmware.s", "/firmware.c",
  ], { "/firmware.c": fs.readFileSync(source) }, headers, "/firmware.s");
  const object = await run("avr-as", ["-mmcu=avr25", "-o", "/firmware.o", "/firmware.s"],
    { "/firmware.s": assembly }, [], "/firmware.o");
  const elf = await run("avr-ld", [
    "-m", "avr25", "-T", "/sysroot/avr/lib/ldscripts/avr25.x",
    "--defsym=__TEXT_REGION_LENGTH__=8K", "--defsym=__DATA_REGION_ORIGIN__=0x800060",
    "--defsym=__DATA_REGION_LENGTH__=512", "--defsym=__stack=0x25f", "-o", "/firmware.elf",
    `${libc}/crtattiny85.o`, "/firmware.o", "-L", libgcc, "-L", libc,
    "--start-group", "-lgcc", "-lc", "-lattiny85", "--end-group",
  ], { "/firmware.o": object }, libraries, "/firmware.elf");
  const hex = await run("objcopy", [
    "-O", "ihex", "-R", ".eeprom", "-R", ".fuse", "-R", ".lock", "-R", ".signature",
    "/firmware.elf", "/firmware.hex",
  ], { "/firmware.elf": elf }, [], "/firmware.hex");
  fs.writeFileSync(output, hex);
}

compile().catch(error => {
  console.error(error);
  process.exitCode = 1;
});