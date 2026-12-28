// Adapted for Zero from Koyori-TTS Large. See third_party/mecari/NOTICE.
// SPDX-License-Identifier: Apache-2.0
const fs = require("node:fs");
const path = require("node:path");
const dir = path.resolve(process.argv[2]);
const id = "mecari_prons_pitch";

function check(status) {
  try { if (!status.ok) throw Error(status.message); }
  finally { status.delete(); }
}

async function main() {
  const m = await require(path.join(dir, "wrap.js"))();
  const engine = new m.MecariWebDemoEngine();
  const decoder = new m.StreamingXzDecompressor();
  const bytes = fs.readFileSync(path.join(dir,"model.xz"));
  const ptr = m.AllocBuffer(bytes.length);
  m.HEAPU8.set(bytes,ptr);
  check(decoder.feedChunkPtr(ptr,bytes.length));
  m.FreeBuffer(ptr);
  check(engine.loadModelFromDecompressor(id,decoder));
  decoder.delete();
  console.log("ready");
  for await (const line of require("node:readline").createInterface({input:process.stdin})) {
    const result = engine.analyze(id,JSON.parse(line));
    try {
      if (!result.ok) {
        const status = result.status;
        console.log(JSON.stringify({error:status.message}));
        status.delete();
        continue;
      }
      const value = result.value, tokens = value.tokens, row = [];
      for (let i=0;i<tokens.size();i++) {
        const token = tokens.get(i), parts = token.pronParts;
        for (let j=0;j<parts.size();j++) {
          const v = parts.get(j);
          row.push([token.surface,v.pronunciation,v.phraseStart,v.accentType,v.hasAccent]);
        }
        parts.delete();
        token.delete();
      }
      tokens.delete();
      value.delete();
      console.log(JSON.stringify(row));
    } finally { result.delete(); }
  }
  engine.delete();
}
main().catch(err=>{console.error(err);process.exitCode=1;});
