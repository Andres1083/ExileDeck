const fs=require("node:fs"), z=require("node:zlib");
fs.mkdirSync("dist/assets",{recursive:true});
fs.copyFileSync("node_modules/tesseract.js-core/tesseract-core-simd-lstm.wasm.js","dist/assets/core.js");
fs.writeFileSync("dist/assets/eng.bin",z.gunzipSync(fs.readFileSync("node_modules/@tesseract.js-data/eng/4.0.0_best_int/eng.traineddata.gz")));
