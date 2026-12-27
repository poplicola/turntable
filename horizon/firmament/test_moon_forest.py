"""Moon forest faces retain terrain material identity and target colors."""
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
import subprocess
import unittest
from firmament import world

class MoonForest(unittest.TestCase):
    def test_legacy_palette_scope_and_object_colors(self):
        normal={'sun':'1817cc91e0cdf757685acfe0ba054a3055e28cac68f98f54f78bab35e10e02e5','ember':'250f00fcb88099d1c6c9309f8905829bc5c79a46a4f28c86f1da5b2d79d87cbd','moon':'0b18cdf1414d6146c681e32716c57147e415d113fff5092dcd9b02e4feb1a3b8'}
        alpine={'sun':'b9d016ef56424066f4c9e0e9c843c76a4a30a97768cdb973f05248c871fc7bb2','ember':'31e5d012af36cdfcd937be11716b20885b62982e8a1f36e88147ebbce3585e9c','moon':'b41d35e557cdbb49f184e253dd613f78e012795d8fee2adcf8ebe8fde5649e2c'}
        for shape in world.SHAPES:
            for light in normal:
                off=world.profile({'shape':shape,'seed':54101,'tree_light':0},light)
                old=world.inks(off,light)
                self.assertEqual(sha256(old).hexdigest(),(alpine if shape=='alpine'else normal)[light])
                on={**off,'tree_light':1};new=world.inks(on,light)
                if shape=='hills'and light=='moon':
                    self.assertEqual([i for i,(a,b)in enumerate(zip(old,new))if a!=b],[38,39,46,47])
                    self.assertEqual(old[64:],new[64:])
                else:self.assertEqual(old,new)

    @unittest.skipUnless(shutil.which('node'),'Node needed for offline palette parity')
    def test_authored_extremes_and_browser_palette_parity(self):
        import hangar
        rows=[]
        for light in ('sun','ember','moon'):
            for shape in world.SHAPES:
                for land,sky in (('#000000','#000000'),('#ffffff','#ffffff'),('#ff00ff','#00ff00'),('#42685a','#2c365f'),('#6d4777','#29234a'),('#8c8763','#1a3045')):
                    for flag in (0,1):
                        style=world.profile({'shape':shape,'seed':54101,'tree_light':flag,'land':land,'sky':sky},light)
                        rows.append({'style':style,'light':light,'hex':world.inks(style,light).hex()})
                    a,b=rows[-2:]
                    self.assertEqual(a['hex'][128:],b['hex'][128:])
                    if shape!='hills'or light!='moon':self.assertEqual(a['hex'],b['hex'])
        with TemporaryDirectory()as tmp:
            page=Path(tmp)/'Hangar.html';hangar.write(page)
            script=page.read_text().split('<script>',1)[1].split('</script>',1)[0]
        script+='\nfor(const row of '+json.dumps(rows)+'){const rgb=landscape.inks(row.style,row.light),bytes=[];for(const [r,g,b]of rgb){const v=(r>>3)|((g>>3)<<5)|((b>>3)<<10);bytes.push(v&255,v>>8)}if(Buffer.from(bytes).toString("hex")!==row.hex)throw Error("Palette mismatch "+JSON.stringify(row.style))}console.log("PASS")'
        result=subprocess.run(['node','-'],input=script,text=True,capture_output=True,timeout=90)
        self.assertEqual(result.returncode,0,result.stderr[-1000:])
        self.assertEqual(result.stdout.strip(),'PASS')

if __name__=='__main__':unittest.main()
