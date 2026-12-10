import json,subprocess,tempfile,unittest
from pathlib import Path
import patch

class PatchTests(unittest.TestCase):
    def node(self,script):
        return json.loads(subprocess.check_output(['node','-e',script],text=True,encoding='utf-8'))

    def test_normalized_local_projects_keep_remote_identity(self):
        result=self.node(patch.NORMALIZER+"console.log(JSON.stringify([normalizeLocalProjectKey('C:/DEMO/Project/'),normalizeLocalProjectKey('c:/demo/project'),normalizeLocalProjectKey('remote:MixedCase')]))")
        self.assertEqual(result,['c:/demo/project','c:/demo/project','remote:MixedCase'])

    def test_page_interleaves_projects_and_pins(self):
        script=patch.NORMALIZER+'function applyThreadListPage(rows,limit,offset){return rows.slice(offset,offset+limit)}\n'+patch.PAGE+"console.log(JSON.stringify(applyCodexDesktopProjectPage([{id:'pin',pinned:true},{id:'a1',isProjectThread:true,projectKey:'C:/Demo/A'},{id:'a2',isProjectThread:true,projectKey:'c:/demo/a/'},{id:'b1',isProjectThread:true,projectKey:'C:/Demo/B'},{id:'c1'}],5,0).map(x=>x.id)))"
        self.assertEqual(self.node(script),['pin','a1','b1','c1','a2'])

    def test_page_applies_offset_after_fair_order(self):
        script=patch.NORMALIZER+'function applyThreadListPage(rows,limit,offset){return rows.slice(offset,offset+limit)}\n'+patch.PAGE+"console.log(JSON.stringify(applyCodexDesktopProjectPage([{id:'a',isProjectThread:true,projectKey:'a'},{id:'b',isProjectThread:true,projectKey:'b'}],1,1).map(x=>x.id)))"
        self.assertEqual(self.node(script),['b'])

    def test_ambiguous_or_missing_anchor_refuses(self):
        for text in ('none','anchor anchor'):
            with self.assertRaises(patch.Incompatible):patch.replace_once(text,'anchor','replacement')

    def test_rollback_restores_original_and_removes_added_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'app';snapshot=base/'snapshot';root.mkdir();snapshot.mkdir()
            (root/'server.js').write_bytes(b'new');(snapshot/'server.js').write_bytes(b'original')
            (root/'public').mkdir();(root/'public/foldable.html').write_bytes(b'added')
            info={'target':str(root),'files':{'server.js':{'existed':True,'originalHash':patch.digest(b'original'),'installedHash':patch.digest(b'new')},'public/foldable.html':{'existed':False,'originalHash':None,'installedHash':patch.digest(b'added')}}}
            (snapshot/'snapshot.json').write_text(json.dumps(info))
            patch.restore(root,snapshot)
            self.assertEqual((root/'server.js').read_bytes(),b'original');self.assertFalse((root/'public/foldable.html').exists())

    def test_rollback_will_not_overwrite_a_newer_update(self):
        with tempfile.TemporaryDirectory() as tmp:
            base=Path(tmp);root=base/'app';snapshot=base/'snapshot';root.mkdir();snapshot.mkdir()
            (root/'server.js').write_bytes(b'newer-update');(snapshot/'server.js').write_bytes(b'original')
            (snapshot/'snapshot.json').write_text(json.dumps({'target':str(root),'files':{'server.js':{'existed':True,'originalHash':patch.digest(b'original'),'installedHash':patch.digest(b'old-patch')}}}))
            with self.assertRaises(patch.Incompatible):patch.restore(root,snapshot)
            self.assertEqual((root/'server.js').read_bytes(),b'newer-update')

    def test_unknown_version_refuses_before_source_read(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'package.json').write_text(json.dumps({'name':'codex-mini','version':'99.0.0'}))
            with self.assertRaises(patch.Incompatible):patch.prepare(root,None,'node')

    def test_route_defaults_are_empty_and_https_required_for_ipv6(self):
        from routes import SERVER
        script="const fs={readFileSync:()=>JSON.stringify({ipv6:{enabled:true,baseUrl:'http://mini.example.com/'},local:{enabled:false,baseUrl:''}})};process.env.GPT_MINI_PUBLIC_ROUTES_FILE='fixture';"+SERVER+"console.log(JSON.stringify(personalIpv6Routes()))"
        result=self.node(script)
        self.assertFalse(result['ipv6']['available']);self.assertEqual(result['ipv6']['baseUrl'],'');self.assertFalse(result['local']['available'])

if __name__=='__main__':unittest.main()
