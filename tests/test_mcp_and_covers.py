import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from xiumi_typesetter.core import from_markdown, read_json, save_article
from xiumi_typesetter.covers import create_template, specification
from xiumi_typesetter.mcp_server import invoke


class CoverTest(unittest.TestCase):
    def test_cli_generates_two_variants_without_overwriting(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'templates'
            command = [sys.executable, '-m', 'xiumi_typesetter', 'cover-template', str(output),
                       '--title', '原创标题', '--subtitle', '正文信息', '--period', 'both']
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(json.loads(result.stdout)['native_psd_created'])
            self.assertEqual(sorted(p.name for p in output.glob('*.jsx')), ['lower.jsx', 'upper.jsx'])
            upper = read_json(output / 'upper.json')
            lower = read_json(output / 'lower.json')
            self.assertEqual(upper['label'], '上篇')
            self.assertEqual(lower['label'], '下篇')
            self.assertEqual(upper['canvas']['square_top'] + upper['canvas']['square_height'], upper['canvas']['height'])
            original = {p.name: p.read_bytes() for p in output.iterdir()}
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(original, {p.name: p.read_bytes() for p in output.iterdir()})

    def test_invalid_content_leaves_no_partial_directory(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / 'templates'
            for options in ({'period':'side'}, {'title':''}, {'title':'a\nb'}, {'font':12}):
                with self.assertRaises(ValueError):
                    create_template(output, **options)
                self.assertFalse(output.exists())
        a = specification()
        a['canvas']['width'] = 1
        self.assertEqual(specification()['canvas']['width'], 2000)


class MCPTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        save_article(self.root, from_markdown('# 合成示例\n\n保留全部正文。'))

    def tearDown(self):
        self.temp.cleanup()

    def test_stdio_initialization_tools_errors_and_recovery(self):
        def request(ident, method, params=None):
            return json.dumps({'jsonrpc':'2.0','id':ident,'method':method,'params':params or {}})
        lines = [request(1,'initialize',{'protocolVersion':'2025-06-18','capabilities':{},'clientInfo':{'name':'test','version':'1'}}),
                 json.dumps({'jsonrpc':'2.0','method':'notifications/initialized'}),
                 request(2,'tools/list'), request(3,'tools/call',{'name':'read_article'}),
                 '{broken', request(4,'tools/call',{'name':'create_cover_template','arguments':{'directory':'../escape'}}),
                 request(5,'tools/call',{'name':'save_article','arguments':{'article':{},'expected_digest':4}}),
                 request(6,'initialize',[]), request(7,'ping'), request(8,'no-such-method')]
        # Explicit malformed params separate from the request helper's default.
        lines[7] = json.dumps({'jsonrpc':'2.0','id':6,'method':'initialize','params':[]})
        result = subprocess.run([sys.executable,'-m','xiumi_typesetter.mcp_server','--workspace',str(self.root)],
                                input='\n'.join(lines)+'\n', capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        responses = [json.loads(line) for line in result.stdout.splitlines()]
        self.assertEqual(len(responses), len(lines)-1)
        by_id = {row['id']:row for row in responses}
        self.assertEqual(by_id[1]['result']['protocolVersion'], '2025-06-18')
        names = {t['name'] for t in by_id[2]['result']['tools']}
        self.assertEqual(len(names), 7)
        article = json.loads(by_id[3]['result']['content'][0]['text'])
        self.assertEqual(article['article']['title'], '合成示例')
        self.assertEqual(len(article['digest']), 64)
        self.assertEqual(by_id[None]['error']['code'], -32700)
        self.assertTrue(by_id[4]['result']['isError'])
        self.assertTrue(by_id[5]['result']['isError'])
        self.assertEqual(by_id[6]['error']['code'], -32602)
        self.assertEqual(by_id[7]['result'], {})
        self.assertEqual(by_id[8]['error']['code'], -32601)

    def test_save_restore_and_portable_export_through_tools(self):
        first = invoke(self.root, 'read_article', {})
        article = first['article']
        article['title'] = '更改后的稿件'
        result = invoke(self.root, 'save_article', {'article':article,'expected_digest':first['digest']})
        self.assertFalse(result['saved_to_xiumi'])
        with self.assertRaises(ValueError):
            invoke(self.root,'save_article',{'article':article,'expected_digest':first['digest']})
        history = invoke(self.root,'list_revisions',{})
        restored = invoke(self.root,'restore_revision',{'name':history[0]['name'],'expected_digest':result['digest']})
        self.assertEqual(restored['article']['title'], '合成示例')
        self.assertIn('更改后的稿件', [r['title'] for r in invoke(self.root,'list_revisions',{})])
        built = invoke(self.root,'build_article',{})
        self.assertTrue((Path(built['export_directory'])/'article.html').is_file())
        self.assertFalse(built['saved_to_xiumi'])

    def test_template_path_and_argument_boundaries(self):
        for directory in ('../escape','/tmp/escape','.', 'a/../../escape','a\\escape'):
            with self.assertRaises(ValueError):
                invoke(self.root,'create_cover_template',{'directory':directory})
        with self.assertRaises(ValueError):
            invoke(self.root,'read_article',{'unrequested':True})
        with self.assertRaises(ValueError):
            invoke(self.root,'create_cover_template',{'directory':'new','period':'invalid'})
        output = invoke(self.root,'create_cover_template',{'directory':'covers/new','period':'下'})
        self.assertEqual(output['periods'], ['下'])
        self.assertTrue((self.root/'covers/new/lower.jsx').is_file())
        self.assertFalse((self.root/'covers/new/upper.jsx').exists())


if __name__ == '__main__':
    unittest.main()
