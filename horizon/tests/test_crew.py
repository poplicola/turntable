"""Check controller roles without a browser. Browser exports also run through crew.cjs."""
from pathlib import Path
from shutil import which
from subprocess import run
from unittest import TestCase, skipUnless


class Crew(TestCase):
    @skipUnless(which("node"), "Gamepad input simulation needs Node")
    def test_two_seats(self):
        src = Path(__file__).resolve().parents[1] / "consolekit/gamepad.js"
        program = """
const assert=require('assert');
const active=new Map(),taps=new Map(),controls={},canvas={focus(){}};
const el=name=>controls[name]??={textContent:'',setAttribute(){}};
const press=(k,n)=>active.set(k,n),release=k=>active.delete(k);
const dialog={open:true}, paused=false, seeking=false;
let pads=[];
const navigator={getGamepads(){return pads}};
""" + src.read_text() + """
function test(left,right,want){
  pads=[left,right].map((buttons,index)=>buttons===null?null:{
    connected:true,id:'Test'+index,index,mapping:'standard',axes:[0,0],
    buttons:Array.from({length:16},(_,j)=>({pressed:buttons.includes(j)}))
  });
  pollPad();
  assert.equal([...active.values()].reduce((m,n)=>m|1<<n,0),want);
}
test([1],[],0);test([],[],0);test([1,12],[0],65);
el('crew').onclick();
test([15],[1],0);test([],[],0);
test([1],[14],0);test([15],[0],18);
test(null,[0],2);test(null,[14],0);
test([14],[],0);test([],[],0);test([14],[1],33);
el('swapSeats').onclick();
test([14],[1],0);test([],[],0);test([1],[14],33);
test([8],[9],12);test(null,null,0);
test([],[],0);test([1],[14,15],1);
disarm();test([1],[14],0);
test([],[],0);test([0],[12],66);
el('crew').onclick();test([0],[12],0);test([],[],0);test([0,12],[1],66);
"""
        run(["node", "-e", program], check=True, timeout=10)
