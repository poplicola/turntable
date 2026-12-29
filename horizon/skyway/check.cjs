// Replay the exported input stream in the same independent core used by Horizon.
const fs=require('fs'),path=require('path'),crypto=require('crypto'),vm=require('vm')
const root=path.resolve(__dirname,'../consolekit'),dest=process.argv[2]
const machine=vm.runInThisContext(fs.readFileSync(path.join(root,'device.js'),'utf8')+'\nmachine')
const rom=fs.readFileSync(path.join(dest,'Wind Atlas.gbc'))
const game=machine(new WebAssembly.Module(fs.readFileSync(path.join(root,'handheld.wasm'))),rom)
let demo=JSON.parse(fs.readFileSync(path.join(dest,'Demo.json')))
if(demo.sha256!==crypto.createHash('sha256').update(rom).digest('hex'))throw Error('Wrong cartridge')
let buttons=Buffer.from(demo.buttons,'base64')
let fp=fs.openSync(path.join(dest,'demo.rgba'),'wx')
let audio=fs.openSync(path.join(dest,'demo.pcm'),'wx')
try {
  for(const mask of buttons){
    const n=game.step(mask)
    fs.writeSync(fp,game.frame)
    fs.writeSync(audio,game.audio.subarray(0,2*n))
  }
} finally {
  fs.closeSync(fp)
  fs.closeSync(audio)
}
if(!game.ram.every(x=>x===255))throw Error('Flight modified save memory')
console.log(buttons.length+' frames replayed in mGBA')
