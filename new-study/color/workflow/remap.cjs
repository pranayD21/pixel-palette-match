const assert = require('node:assert/strict');
const fs = require('node:fs');
const iq = require('image-q');
const { PNG } = require('pngjs');

function paletteFrom(colors, transparentBlack = false) {
  assert(Array.isArray(colors) && colors.length > 0, 'Expected a nonempty RGB palette');
  const palette = new iq.utils.Palette();
  if (transparentBlack) palette.add(iq.utils.Point.createByRGBA(0, 0, 0, 0));
  for (const rgb of colors) {
    assert(Array.isArray(rgb) && rgb.length === 3 &&
      rgb.every(v => Number.isInteger(v) && v >= 0 && v <= 255), 'Expected RGB byte triplets');
    palette.add(iq.utils.Point.createByRGBA(...rgb, 255));
  }
  return palette;
}

function readRgbPng(path) {
  const png = PNG.sync.read(fs.readFileSync(path));
  assert(png.depth === 8 && png.colorType === 2 && !png.alpha && !png.transColor, 'Expected an opaque 8-bit RGB PNG');
  return png;
}

function remap(png, palette) {
  // image-q 4.0.0 reads the entire backing buffer, ignoring view offsets.
  const rgba = Uint8Array.from(png.data);
  const pixels = iq.utils.PointContainer.fromUint8Array(rgba, png.width, png.height);
  const output = iq.applyPaletteSync(pixels, palette, {
    colorDistanceFormula: 'ciede2000',
    imageQuantization: 'nearest',
  });
  return { width: png.width, height: png.height, data: Buffer.from(output.toUint8Array()) };
}

if (require.main === module) {
  const [input, palettePath, output, mode, ...extra] = process.argv.slice(2);
  assert(input && palettePath && output && !extra.length &&
    (!mode || mode === '--transparent-black'),
    'Usage: node remap.cjs INPUT.png PALETTE.json OUTPUT.png [--transparent-black]');
  const palette = paletteFrom(JSON.parse(fs.readFileSync(palettePath)), Boolean(mode));
  const result = remap(readRgbPng(input), palette);
  fs.writeFileSync(output, PNG.sync.write(result, { colorType: mode ? 6 : 2 }));
}

module.exports = { paletteFrom, readRgbPng, remap };
