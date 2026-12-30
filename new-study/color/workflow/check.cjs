const assert = require('node:assert/strict');
const fs = require('node:fs');
const { execFileSync } = require('node:child_process');
const path = require('node:path');
const iq = require('image-q');
const { PNG } = require('pngjs');
const { paletteFrom, readRgbPng, remap } = require('./remap.cjs');

const [input, sharmaPath, queryPath, output] = process.argv.slice(2);
const { colors, groups } = JSON.parse(fs.readFileSync(queryPath, 'utf8'));
const calculator = new iq.distance.CIEDE2000();
const toLab = ([r, g, b]) => iq.conversion.rgb2lab(r, g, b);
const raw = (rgb, point) => calculator.calculateRaw(...rgb, 255, ...point.rgba);

function argmin(points, score) {
  let best = Infinity;
  let index = -1;
  points.forEach((point, i) => {
    const value = score(point);
    if (value < best) {
      best = value;
      index = i;
    }
  });
  return index;
}

function pointIndices(palette) {
  const points = palette.getPointContainer().getPointArray();
  const indices = new Map();
  points.forEach((p, i) => {
    if (!indices.has(p.uint32)) indices.set(p.uint32, i);
  });
  return indices;
}

function outputIndex(pixels, offset, indices) {
  const index = indices.get(pixels.readUInt32LE(offset));
  assert(index !== undefined, 'Output escaped the supplied palette');
  return index;
}

function checkImage(png, includeTransparentBlack) {
  const palette = paletteFrom(colors, includeTransparentBlack);
  const actual = remap(png, palette);
  const indices = pointIndices(palette);
  const points = palette.getPointContainer().getPointArray();
  const labs = points.map(p => ({ lab: toLab(p.rgba), alpha: p.a }));
  const memo = new Map();
  const samples = [];
  let transparentPixels = 0;
  for (let offset = 0; offset < png.data.length; offset += 4) {
    const key = png.data.readUInt32LE(offset);
    const rgb = [...png.data.subarray(offset, offset + 3)];
    if (!memo.has(key)) {
      const lab = toLab(rgb);
      // Mirror the released sqrt and alpha term, caching only RGB-to-Lab.
      memo.set(key, argmin(labs, p => {
        const alpha = (p.alpha - 255) * (25 / 255);
        return Math.sqrt(calculator.calculateRawInLab(lab, p.lab) + alpha * alpha);
      }));
    }
    const native = outputIndex(actual.data, offset, indices);
    assert.equal(native, memo.get(key));
    if (includeTransparentBlack && native === 0) transparentPixels++;
    if (!includeTransparentBlack && (offset / 4) % 997 === 0) {
      samples.push({ rgb, native, lab: toLab(rgb) });
    }
  }
  return { actual, uniqueRgb: memo.size, transparentPixels, samples };
}

const png = readRgbPng(input);
const opaque = checkImage(png, false);
const sentinel = checkImage(png, true);
const palettePath = output + '.json';
fs.writeFileSync(palettePath, JSON.stringify(colors));
execFileSync(process.execPath, [path.join(__dirname, 'remap.cjs'), input, palettePath, output]);
assert.deepEqual(readRgbPng(output).data, opaque.actual.data);

const palette = paletteFrom(colors);
const points = palette.getPointContainer().getPointArray();
const results = {};
for (const [name, queries] of Object.entries(groups)) {
  const strip = { width: queries.length, height: 1, data: Buffer.from(queries.flatMap(rgb => [...rgb, 255])) };
  const mapped = remap(strip, palette).data;
  const indices = pointIndices(palette);
  results[name] = queries.map((rgb, i) => {
    const native = outputIndex(mapped, i * 4, indices);
    assert.equal(native, argmin(points, p => raw(rgb, p)));
    return { rgb, native, lab: toLab(rgb) };
  });
}
// An opaque black source can map to transparent black when that slot is enabled.
const black = { width: 1, height: 1, data: Buffer.from([0, 0, 0, 255]) };
const blackPath = output + '.black.png';
const whitePalettePath = output + '.white.json';
const alphaOutput = output + '.alpha.png';
fs.writeFileSync(blackPath, PNG.sync.write(black, { colorType: 2 }));
fs.writeFileSync(whitePalettePath, JSON.stringify([[255, 255, 255]]));
execFileSync(process.execPath, [
  path.join(__dirname, 'remap.cjs'), blackPath, whitePalettePath, alphaOutput, '--transparent-black',
]);
assert.deepEqual(PNG.sync.read(fs.readFileSync(alphaOutput)).data, Buffer.from([0, 0, 0, 0]));

const duplicate = paletteFrom([[1, 2, 3], [1, 2, 3]]);
assert.equal(duplicate.getNearestColor(calculator, iq.utils.Point.createByRGBA(1, 2, 3, 255)),
  duplicate.getPointContainer().getPointArray()[0]);

const asLab = ([L, a, b]) => ({ L, a, b });
const sharma = fs.readFileSync(sharmaPath, 'utf8').trim().split(/\r?\n/).map(line => {
  const row = line.trim().split(/\s+/).map(Number);
  return { row, native: Math.sqrt(calculator.calculateRawInLab(asLab(row), asLab(row.slice(3)))) };
});
assert.equal(sharma.length, 34);
console.log(JSON.stringify({
  groups: { ...results, kodim23_stride_997: opaque.samples },
  paletteLab: colors.map(toLab),
  sharma,
  image: { width: png.width, height: png.height, uniqueRgb: opaque.uniqueRgb,
    pixelsPerMode: png.width * png.height, nativeScanMismatches: 0,
    transparentPixelsWithSentinel: sentinel.transparentPixels },
}));
