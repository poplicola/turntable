"""Release checks reject damaged copies without modifying the receiver."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import releasecheck

class ReleaseCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'kit'
        self.root.mkdir()
        (self.root / 'Scene One.png').write_bytes(b'picture')
        (self.root / 'Start Here.html').write_text('<a href="Scene%20One.png">Scene</a><video poster="Scene%20One.png"></video>')
        self.sign()
    def sign(self):
        (self.root / 'SHA256SUMS.txt').write_text(''.join(sha256(p.read_bytes()).hexdigest()+'  '+p.relative_to(self.root).as_posix()+'\n' for p in sorted(self.root.rglob('*')) if p.is_file() and p.name != 'SHA256SUMS.txt'))
    def test_receipt_and_read_only(self):
        before = {p.name:p.read_bytes() for p in self.root.iterdir()}
        result = releasecheck.verify(self.root)
        self.assertEqual(result['files_verified'],3)
        self.assertEqual(result['landing_resources_verified'],1)
        self.assertEqual(result['browser_runtime'],'not checked')
        self.assertFalse(result['hardware_verified'])
        self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.iterdir()})
    def test_changed_payload(self):
        (self.root/'Scene One.png').write_bytes(b'damaged')
        with self.assertRaisesRegex(ValueError,'checksum differs'):releasecheck.verify(self.root)
    def test_missing_payload(self):
        (self.root/'Scene One.png').unlink()
        with self.assertRaisesRegex(ValueError,'Missing'):releasecheck.verify(self.root)
    def test_unlisted_payload(self):
        (self.root/'unexpected.txt').write_text('extra')
        with self.assertRaisesRegex(ValueError,'inventory differs'):releasecheck.verify(self.root)
    def test_broken_and_external_links(self):
        for target in ['lost.png','../outside.png','https://example.invalid/a','//example.invalid/a','%2e%2e/outside.png']:
            with self.subTest(target=target):
                (self.root/'Start Here.html').write_text('<img src="'+target+'">');self.sign()
                with self.assertRaises(ValueError):releasecheck.verify(self.root)
    def test_duplicate_manifest(self):
        p=self.root/'SHA256SUMS.txt';p.write_text(p.read_text()*2)
        with self.assertRaisesRegex(ValueError,'Duplicate'):releasecheck.verify(self.root)
    def test_midcheck_change(self):
        original=releasecheck.Links.feed
        def mutate(parser,text):
            original(parser,text);(self.root/'Scene One.png').write_bytes(b'changed while parsing')
        with patch.object(releasecheck.Links,'feed',mutate):
            with self.assertRaisesRegex(ValueError,'changed during'):releasecheck.verify(self.root)
    def test_receipt_location_and_no_overwrite(self):
        args=SimpleNamespace(folder=self.root,out=self.root/'receipt.json')
        with self.assertRaisesRegex(ValueError,'outside'):releasecheck.run(args)
        args.out=self.root.parent/'receipt.json'
        with redirect_stdout(StringIO()):releasecheck.run(args)
        saved=args.out.read_bytes()
        with self.assertRaises(FileExistsError):releasecheck.run(args)
        self.assertEqual(saved,args.out.read_bytes())

    def test_dot_relative_and_srcset_inventory(self):
        (self.root/'Start Here.html').write_text('<img src="./Scene%20One.png" srcset="./Scene%20One.png 1x, Scene%20One.png 2x">')
        self.sign()
        report=releasecheck.verify(self.root)
        self.assertEqual(report['landing_resources_verified'],1)
        self.assertIn('srcset',report['checked_attributes'])
        self.assertEqual(report['css_resources'],'not checked')
        self.assertEqual(report['fragment_targets'],'not checked')
    def test_external_and_missing_srcset(self):
        for source in ['Scene%20One.png 1x, https://example.invalid/a.png 2x',
                       'Scene%20One.png 320w, missing.png 640w',
                       '//example.invalid/a.png']:
            with self.subTest(source=source):
                (self.root/'Start Here.html').write_text('<source srcset="'+source+'">')
                self.sign()
                with self.assertRaises(ValueError):releasecheck.verify(self.root)
    def test_symlinks_are_rejected_even_when_dangling(self):
        for target in ['missing.txt','Scene One.png','.',str(self.root.parent)]:
            with self.subTest(target=target):
                link=self.root/'shortcut';link.symlink_to(target)
                try:
                    self.sign()
                    with self.assertRaisesRegex(ValueError,'Symlink'):releasecheck.verify(self.root)
                finally:link.unlink()
    def test_symlink_added_during_check(self):
        original=releasecheck.Links.feed
        def mutate(parser,text):
            original(parser,text);(self.root/'late-link').symlink_to('missing')
        with patch.object(releasecheck.Links,'feed',mutate):
            with self.assertRaisesRegex(ValueError,'Symlink'):releasecheck.verify(self.root)

    def test_nested_pages_and_parent_resources(self):
        (self.root/'Game').mkdir()
        (self.root/'Game'/'Play.html').write_text('<a href="../Start%20Here.html">Home</a><img src="../Scene%20One.png">')
        self.sign()
        result=releasecheck.verify(self.root)
        self.assertEqual(result['html_pages_verified'],2)
        self.assertEqual(result['page_resources']['Game/Play.html'],['Scene One.png','Start Here.html'])
        self.assertEqual(result['page_resources_verified'],3)
    def test_unlinked_nested_page_broken_resource(self):
        (self.root/'Game').mkdir()
        nested=self.root/'Game'/'Review.htm'
        for target in ['missing.png','../../outside.png','%2e%2e/%2e%2e/outside.png',
                       'https://example.invalid/a.png','//example.invalid/a.png','/Scene%20One.png',
                       '..%5cScene%20One.png']:
            with self.subTest(target=target):
                nested.write_text('<video poster="'+target+'"></video>');self.sign()
                with self.assertRaises(ValueError):releasecheck.verify(self.root)
    def test_nested_embedded_resources_report_limits(self):
        (self.root/'Embedded.HTML').write_text('<img src="data:image/png;base64,AAAA"><a href="blob:null/id">Save</a>')
        self.sign()
        result=releasecheck.verify(self.root)
        self.assertEqual(result['html_pages_verified'],2)
        self.assertEqual(result['page_resources']['Embedded.HTML'],[])
        self.assertEqual(result['embedded_data_and_blob_urls'],'not checked')
    def test_nested_change_during_parse(self):
        nested=self.root/'Review.html';nested.write_text('<img src="Scene%20One.png">');self.sign()
        original=releasecheck.Links.feed
        def mutate(parser,text):
            original(parser,text)
            if text.startswith('<img'):nested.write_text('changed')
        with patch.object(releasecheck.Links,'feed',mutate):
            with self.assertRaisesRegex(ValueError,'changed during'):releasecheck.verify(self.root)

    def test_html_base_rejected_instead_of_misresolved(self):
        (self.root/'Review.html').write_text('<base href="Start%20Here.html"><img src="Scene%20One.png">')
        self.sign()
        with self.assertRaisesRegex(ValueError,'base href'):releasecheck.verify(self.root)

    def test_standalone_bootstrap_needs_no_game_modules(self):
        import json, os, shutil, subprocess, sys
        # Copy only the launcher and checker; game modules/requirements are absent.
        source=self.root.parent/'bare-source';source.mkdir()
        for name in ('start.py','releasecheck.py'):
            shutil.copyfile(Path(releasecheck.__file__).parent/name,source/name)
        command=[sys.executable,'-S',str(source/'start.py'),'release-check',str(self.root)]
        result=subprocess.run(command,capture_output=True,text=True,
                              env={**os.environ,'HORIZON_BOOTSTRAP':'1'})
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(json.loads(result.stdout)['files_verified'],3)
        self.assertFalse((source/'.workshop').exists())
        (self.root/'Scene One.png').write_bytes(b'broken')
        result=subprocess.run(command,capture_output=True,text=True)
        self.assertEqual(result.returncode,2)
        self.assertIn('checksum differs',result.stderr)
        self.assertNotIn('Traceback',result.stderr)
        self.assertFalse((source/'.workshop').exists())
