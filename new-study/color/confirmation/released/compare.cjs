const fs = require('node:fs');
const { PNG } = require('../../workflow/node_modules/pngjs');
const { paletteFrom, readRgbPng, remap } = require('../../workflow/remap.cjs');
const [addon, directory] = process.argv.slice(2);
const native = require(addon);
const jobs = JSON.parse(fs.readFileSync(directory+'/jobs.json'));
const outputs = {}, times = [];
function run(method,job) {
  const source = readRgbPng(directory+'/'+job+'.png');
  const colors = JSON.parse(fs.readFileSync(directory+'/'+job+'.json'));
  const mapped = method==='native' ? {width:source.width,height:source.height,data:native(source.data,Buffer.from(colors.flat()))}
                                 : remap(source,paletteFrom(colors));
  fs.writeFileSync(directory+'/'+method+'.png', PNG.sync.write(mapped,{colorType:2}));
}
for(let round=0;round<9;round++) {
  for(let i=0;i<jobs.length;i++) {
    const job=jobs[i];
    for(const method of ((round+i)%2?['native','released']:['released','native'])) {
      const start=process.hrtime.bigint();
      run(method, job);
      const ns=Number(process.hrtime.bigint()-start);
      if(round) times.push({round,job,method,ns});
    }
    if(!fs.readFileSync(directory+'/native.png').equals(fs.readFileSync(directory+'/released.png'))) throw Error('different PNG '+job);
  }
}
console.log(JSON.stringify({times, node:process.version,matching_png_bytes:true},null,2));
