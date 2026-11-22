// Code-native app mark, rendered to PNG without third-party libraries.
import { deflateSync } from 'node:zlib';
import { writeFileSync, mkdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const output = fileURLToPath(new URL('../public/', import.meta.url));
mkdirSync(output, { recursive: true });
function crc32(bytes) {
  let crc = 0xffffffff;
  for (const byte of bytes) { crc ^= byte; for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1)); }
  return (crc ^ 0xffffffff) >>> 0;
}
function chunk(type, data) {
  const kind = Buffer.from(type), len = Buffer.alloc(4), check = Buffer.alloc(4);
  len.writeUInt32BE(data.length); check.writeUInt32BE(crc32(Buffer.concat([kind, data])));
  return Buffer.concat([len, kind, data, check]);
}
for (const size of [192, 512]) {
  const pixels = Buffer.alloc((size * 3 + 1) * size);
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) {
    const sx = x / size * 512, sy = y / size * 512;
    const bars = [[136, 194, 318], [216, 152, 360], [296, 184, 328], [376, 226, 286]];
    const inside = bars.some(([cx, top, bottom]) => { const cy = Math.min(bottom, Math.max(top, sy)); return (sx - cx) ** 2 + (sy - cy) ** 2 < 14 ** 2; });
    const i = y * (size * 3 + 1) + 1 + x * 3;
    pixels.set(inside ? [225, 237, 189] : [36, 78, 62], i);
  }
  const header = Buffer.alloc(13); header.writeUInt32BE(size, 0); header.writeUInt32BE(size, 4); header[8] = 8; header[9] = 2;
  writeFileSync(output + `/icon-${size}.png`, Buffer.concat([Buffer.from([137,80,78,71,13,10,26,10]), chunk('IHDR', header), chunk('IDAT', deflateSync(pixels)), chunk('IEND', Buffer.alloc(0))]));
}
