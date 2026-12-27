const select=document.getElementById('romChoice'),file=document.getElementById('romFile');
const output=document.getElementById('choiceStatus'),openGame=document.getElementById('launchROM');
let image=null,version=0;
select.onclick=()=>file.click();
file.onchange=()=>{
 const f=file.files[0];file.value='';
 if(f)openFile(f)
};
document.ondragover=e=>e.preventDefault();
document.ondrop=e=>{
 e.preventDefault();
 if(!document.querySelector('#turntablePlayer')?.shadowRoot.querySelector('dialog')?.open&&e.dataTransfer.files.length===1)openFile(e.dataTransfer.files[0]);
};
async function openFile(f){
 const serial=++version;
 openGame.disabled=true;image=null;
 document.getElementById('rescueHelp').hidden=true;
 try{
   if(!/\.gbc?$/i.test(f.name)||f.size<32768||f.size>8388608)throw Error('Choose a .gbc or .gb cartridge up to 8 MiB.');
   const data=new Uint8Array(await f.arrayBuffer());
   if(serial!==version)return;
   if(data[328]>8||(32768<<data[328])!==data.length)throw Error('That file looks incomplete. Choose the exported cartridge.');
   let sum=0,header=0;
   for(let i=0;i<data.length;i++)if(i!==334&&i!==335)sum+=data[i];
   for(let i=308;i<333;i++)header-=data[i]+1;
   if((header&255)!==data[333]||(sum&65535)!==data[334]*256+data[335])throw Error('The checksums don’t match. Export the game again.');
   document.getElementById('rescueHelp').hidden=String.fromCharCode(...data.slice(0x4028,0x4030))!=='RESCUE01';
   image=data;openGame.disabled=false;output.textContent=f.name+' · '+(data.length>>10)+' KiB';
   openGame.focus();
 }catch(e){if(serial===version)output.textContent=e.message}
}
