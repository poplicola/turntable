// A fresh core per play. Files and audio belong to the surrounding page.
// The emulator can only see these two byte arrays and the clock.
function machine(module,rom,save){
 let core;
 const unsupported=()=>52;
 const wasi={
  clock_time_get:(id,precision,p)=>{
   new DataView(core.memory.buffer).setBigUint64(p,BigInt(Date.now())*1000000n,true);
   return 0;
  },
  environ_sizes_get:(count,size)=>{
   const data=new DataView(core.memory.buffer);
   data.setUint32(count,0,true);data.setUint32(size,0,true);
   return 0;
  },
  environ_get:()=>0,fd_close:unsupported,fd_write:unsupported,
  fd_read:unsupported,fd_sync:unsupported,fd_seek:unsupported
 };
 const noPath=()=>-44;
 const env={__syscall_getcwd:noPath,__syscall_ftruncate64:noPath,
            __syscall_utimensat:noPath,_msync_js:noPath};
 core=new WebAssembly.Instance(module,{wasi_snapshot_preview1:wasi,env}).exports;
 core._initialize();
 const mem=core.memory.buffer;
 if(![32768,65536,131072,262144,524288,1048576,2097152,4194304,8388608].includes(rom.length)
    ||rom.length!==(32768<<rom[328])||rom[328]>8)throw Error('Check the cartridge size.');
 const size=[0,2048,8192,32768,131072,65536][rom[329]];
 if(size===undefined||(save&&save.length!==size))throw Error('That save size does not match this game.');
 new Uint8Array(mem,core.cartridge(),rom.length).set(rom);
 const ram=new Uint8Array(mem,core.ram(),size);
 if(save)ram.set(save);else ram.fill(255);
 if(!core.boot(rom.length,size))throw Error('Cannot start that cartridge.');
 // Keep a rewind point only inside this instance. Omit the immutable
 // cartridge array and the unallocated tail of the fixed WebAssembly heap.
 const heap=new Uint8Array(mem),start=core.cartridge(),end=start+8388608;
 function checkpoint(){
   const high=core.used();
   if(high<end||high>heap.length)throw Error('Player memory limit exceeded');
   const a=heap.slice(0,start),b=heap.slice(end,high);
   return ()=>{
     heap.fill(0,high,Math.max(high,core.used()));
     heap.set(a,0);heap.set(b,end);
   };
 }
 return {checkpoint,step:core.step,flight:core.flight,frame:new Uint8ClampedArray(mem,core.picture(),160*144*4),
         audio:new Int16Array(mem,core.samples(),4096),ram};
}
