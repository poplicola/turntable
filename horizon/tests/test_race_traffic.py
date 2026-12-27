"""Pace-boat options survive course encoding and independent browser packing."""
import json,subprocess,shutil,unittest
from pathlib import Path
from channel.course import defaults,encode,as_color,LIGHTS

class RaceTraffic(unittest.TestCase):
    def test_legacy_and_explicit_zero_are_same(self):
        a=defaults()
        for c in a:c.pop('rivals',None)
        old=encode(a)
        for c in a:c['rivals']=0
        self.assertEqual(encode(a),old)
        self.assertEqual([old[8+128*i+61]for i in range(3)],[0,0,0])

    def test_counts_and_strict_types(self):
        for value in (0,1,2):
            a=defaults()
            for c in a:c['rivals']=value
            self.assertEqual([encode(a)[8+128*i+61]for i in range(3)],[value]*3)
        for value in (-1,3,True,False,None,'1',1.5,[],{}):
            a=defaults();a[1]['rivals']=value
            with self.subTest(value=value),self.assertRaises(ValueError):encode(a)

    @unittest.skipUnless(shutil.which('node'),'Node checks browser schema and binary parity')
    def test_browser_validation_and_config_bytes(self):
        text=(Path(__file__).parents[1]/'channel/editor.html').read_text()
        functions=text[text.index('function valid(all)'):text.index('function download(')]
        cases=[]
        for value in (0,1,2,-1,3,True,False,None,'1',1.5,[],{}):
            a=defaults();a[0]['rivals']=value;cases.append(a)
        legacy=defaults()
        for c in legacy:c.pop('rivals',None)
        cases.append(legacy)
        kit={'config':512,'songOffset':1024,'palette':{k:[as_color(c)for row in colors for c in row]for k,colors in LIGHTS.items()}}
        script='const kit='+json.dumps(kit)+';const cases='+json.dumps(cases)+';let tracks;const rom=new Uint8Array(4096);const validMusic=()=>true;const compile=()=>new Uint8Array(128);\n'+functions+'\nconsole.log(JSON.stringify(cases.map(c=>{tracks=c;return valid(c)?Array.from(build().slice(512,896)):null})));'
        result=subprocess.run(['node','-'],input=script,text=True,capture_output=True,check=True)
        actual=json.loads(result.stdout)
        for case,raw in zip(cases,actual):
            try:expected=list(encode(case)[8:])
            except ValueError:expected=None
            self.assertEqual(raw,expected)

if __name__=='__main__':unittest.main()
