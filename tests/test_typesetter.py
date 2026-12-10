import base64
import copy
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from xiumi_typesetter.core import (ConflictError, article_digest, asset_path, export, from_markdown,
                                   read_json, render, report, restore_article, revisions, save_article, validate)
from xiumi_typesetter.server import make_server

PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jC1kAAAAASUVORK5CYII=')


class CoreTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / 'assets').mkdir()
        (self.root / 'assets/photo.png').write_bytes(PNG)
        self.article = from_markdown('# 真实的标题\n\n第一段**重点**。\n\n## 第二节\n\n![图注](assets/photo.png)\n\n> 引用\n\n- A\n- B\n\n---\n\n结束。')

    def tearDown(self):
        self.temp.cleanup()

    def test_markdown_and_export_keep_every_block_and_image(self):
        self.assertEqual([b['type'] for b in self.article['blocks']], ['paragraph', 'heading', 'image', 'quote', 'list', 'divider', 'paragraph'])
        result = export(self.root, self.article)
        self.assertEqual(result['image_count'], 1)
        self.assertEqual(result['local_images_need_upload'], ['assets/photo.png'])
        self.assertFalse(result['saved_to_xiumi'])
        text = (self.root / 'out/article.html').read_text(encoding='utf-8')
        self.assertIn('assets/' + hashlib.sha256(PNG).hexdigest() + '.png', text)
        self.assertIn('<strong>重点</strong>', text)
        self.assertIn('结束。', text)
        self.assertEqual((self.root / 'assets/photo.png').read_bytes(), PNG)

    def test_html_and_url_injection_cannot_become_scripts(self):
        self.article['title'] = '<script>alert(1)</script>'
        self.article['blocks'][0]['text'] = '<img src=x onerror=alert(1)>'
        text = render(self.article, self.root)
        self.assertNotIn('<script>', text)
        self.assertIn('&lt;script&gt;', text)
        self.article['blocks'][2]['src'] = 'javascript:alert(1)'
        with self.assertRaises(ValueError):
            render(self.article, self.root)

    def test_asset_escape_and_output_symlinks_rejected(self):
        for src in ('assets/../../secret.png', 'assets/%2e%2e/secret.png', '/etc/passwd'):
            with self.assertRaises(ValueError):
                asset_path(self.root, src)
        outside = self.root / 'other'
        outside.mkdir()
        try:
            (self.root / 'out').symlink_to(outside, target_is_directory=True)
        except OSError:
            self.skipTest('Symlinks unavailable on this platform')
        with self.assertRaises(ValueError):
            export(self.root, self.article)
        self.assertEqual(list(outside.iterdir()), [])

    def test_previous_revision_is_retained_exactly(self):
        save_article(self.root, self.article)
        original = (self.root / 'article.json').read_bytes()
        self.article['title'] = '下一版'
        save_article(self.root, self.article)
        revisions = list((self.root / 'revisions').glob('*.json'))
        self.assertEqual(len(revisions), 1)
        self.assertEqual(revisions[0].read_bytes(), original)
        self.assertEqual(read_json(self.root / 'article.json')['title'], '下一版')

    def test_missing_image_is_an_error(self):
        (self.root / 'assets/photo.png').unlink()
        with self.assertRaisesRegex(ValueError, '缺失'):
            export(self.root, self.article)

    def test_missing_image_can_be_saved_and_diagnosed(self):
        (self.root / 'assets/photo.png').unlink()
        save_article(self.root, self.article)
        result = report(self.article, self.root, allow_missing=True)
        self.assertEqual(result['missing_images'], ['assets/photo.png'])
        self.assertIn('第一段', render(self.article, self.root, allow_missing=True))

    def test_export_is_portable_and_preserves_each_version(self):
        first = export(self.root, self.article)
        original_build = Path(first['export_directory'])
        original_html = (original_build / 'article.html').read_bytes()
        self.article['title'] = '另一个导出'
        second = export(self.root, self.article)
        self.assertNotEqual(first['export_directory'], second['export_directory'])
        self.assertEqual((original_build / 'article.html').read_bytes(), original_html)
        moved = self.root / 'portable'
        shutil.copytree(original_build, moved)
        (self.root / 'assets/photo.png').unlink()
        name = hashlib.sha256(PNG).hexdigest() + '.png'
        self.assertEqual((moved / 'assets' / name).read_bytes(), PNG)
        self.assertNotIn(b'../assets', original_html)

    def test_stale_save_cannot_overwrite_and_restore_keeps_current(self):
        save_article(self.root, self.article)
        old_digest = article_digest(self.root)
        self.article['title'] = '新稿'
        save_article(self.root, self.article, expected_digest=old_digest)
        with self.assertRaises(ConflictError):
            save_article(self.root, self.article, expected_digest=old_digest)
        prior = revisions(self.root)[0]['name']
        restored = restore_article(self.root, prior)
        self.assertEqual(restored['title'], '真实的标题')
        self.assertIn('新稿', [row['title'] for row in revisions(self.root)])
        with self.assertRaises(ValueError):
            restore_article(self.root, '../article.json')

    def test_modified_content_invalidates_online_verification(self):
        self.article['workflow'].update(saved=True, reopened=True, full_mobile_preview=True)
        save_article(self.root, self.article)
        self.article['title'] = '更改后的标题'
        save_article(self.root, self.article)
        self.assertFalse(read_json(self.root / 'article.json')['workflow']['saved'])

    def test_image_names_with_fragments_are_url_encoded(self):
        (self.root / 'assets/a #一.png').write_bytes(PNG)
        self.article['blocks'][2]['src'] = 'assets/a #一.png'
        self.assertIn('a%20%23%E4%B8%80.png', render(self.article, self.root))


class ServerTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        (self.root / 'assets').mkdir()
        self.article = from_markdown('# 本地稿件\n\n保留原文。')
        save_article(self.root, self.article)
        self.server = make_server(self.root, 0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = 'http://127.0.0.1:%d' % self.server.server_port
        self.token = self.request('/api/session')['token']
        self.digest = self.request('/api/article')['digest']

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.temp.cleanup()

    def request(self, route, data=None, headers=None):
        hdr = headers or {}
        req = Request(self.base + route, data=json.dumps(data).encode() if data is not None else None,
                      headers=hdr)
        with urlopen(req, timeout=4) as f:
            return json.load(f)

    def test_no_filesystem_listing_or_cross_origin_mutation(self):
        for route in ('/article.json', '/.env', '/assets/../../article.json'):
            with self.assertRaises(HTTPError):
                self.request(route)
        for headers in ({}, {'X-Xiumi-Token': self.token, 'Origin': 'https://example.org'}, {'Host': 'evil.invalid'}):
            with self.assertRaises(HTTPError) as caught:
                self.request('/api/save', self.article, headers)
            self.assertEqual(caught.exception.code, 403)

    def test_upload_render_save_export_real_http(self):
        headers = {'X-Xiumi-Token': self.token, 'Content-Type': 'application/json'}
        result = self.request('/api/upload', {'name': 'sample.png', 'data': base64.b64encode(PNG).decode()}, headers)
        self.article['blocks'].append({'type': 'image', 'src': result['src']})
        response = self.request('/api/render', self.article, headers)
        self.assertIn('/assets/', response['html'])
        self.assertEqual(response['report']['image_count'], 1)
        saved = self.request('/api/save', {'article': self.article, 'expected_digest': self.digest}, headers)
        self.assertTrue(saved['saved_locally'])
        self.assertFalse(saved['saved_to_xiumi'])
        exported = self.request('/api/export', self.article, headers)
        self.assertEqual(exported['block_count'], 2)
        self.assertTrue((self.root / 'out/article.html').is_file())
        with self.assertRaises(HTTPError):
            self.request('/api/upload', {'name': 'x.svg', 'data': base64.b64encode(b'<svg/>').decode()}, headers)

    def test_stale_editor_gets_conflict_without_losing_either_version(self):
        headers = {'X-Xiumi-Token': self.token}
        self.article['title'] = '第一个窗口已保存'
        self.request('/api/save', {'article': self.article, 'expected_digest': self.digest}, headers)
        self.article['title'] = '第二个旧窗口'
        with self.assertRaises(HTTPError) as caught:
            self.request('/api/save', {'article': self.article, 'expected_digest': self.digest}, headers)
        self.assertEqual(caught.exception.code, 409)
        self.assertEqual(read_json(self.root / 'article.json')['title'], '第一个窗口已保存')

    def test_missing_images_do_not_prevent_startup_or_render(self):
        headers = {'X-Xiumi-Token': self.token}
        self.article['blocks'].append({'type': 'image', 'src': 'assets/missing.png'})
        saved = self.request('/api/save', {'article': self.article, 'expected_digest': self.digest}, headers)
        response = self.request('/api/render', self.article, headers)
        self.assertEqual(response['fragment'], '')
        self.assertEqual(response['report']['missing_images'], ['assets/missing.png'])
        other = make_server(self.root, 0)
        other.server_close()
        history = self.request('/api/revisions')
        restored = self.request('/api/revision', {'name': history[0]['name']}, headers)
        self.assertEqual(len(restored['blocks']), 1)

    def test_malformed_input_returns_error_and_server_remains_available(self):
        headers = {'X-Xiumi-Token': self.token}
        for payload in ({'blocks': []}, {'schema_version':1,'title':'bad','blocks':[{'type':[]}]}):
            with self.assertRaises(HTTPError) as caught:
                self.request('/api/render', payload, headers)
            self.assertEqual(caught.exception.code, 400)
        self.assertTrue(self.request('/api/article')['article']['title'])


class CLITest(unittest.TestCase):
    def test_init_check_build_and_refuse_overwrite(self):
        with tempfile.TemporaryDirectory() as folder:
            workspace = str(Path(folder) / 'demo')
            def call(*args):
                return subprocess.run([sys.executable, '-m', 'xiumi_typesetter', *args], capture_output=True, text=True)
            self.assertEqual(call('init', workspace, '--title', '公开示例').returncode, 0)
            self.assertNotEqual(call('init', workspace).returncode, 0)
            self.assertEqual(call('check', workspace).returncode, 0)
            self.assertEqual(call('build', workspace).returncode, 0)
            skills = str(Path(folder) / 'skills')
            self.assertEqual(call('install-skill', '--directory', skills).returncode, 0)
            self.assertTrue((Path(skills) / 'xiumi-typesetter/SKILL.md').is_file())
            self.assertNotEqual(call('install-skill', '--directory', skills).returncode, 0)
            installed = Path(skills) / 'xiumi-typesetter/SKILL.md'
            installed.write_text('旧版用户自定义内容', encoding='utf-8')
            self.assertEqual(call('install-skill', '--directory', skills, '--update').returncode, 0)
            backups = list((Path(skills) / '.xiumi-typesetter-backups').glob('*/xiumi-typesetter/SKILL.md'))
            self.assertEqual(backups[0].read_text(encoding='utf-8'), '旧版用户自定义内容')
            self.assertTrue(installed.read_text(encoding='utf-8').startswith('---'))


if __name__ == '__main__':
    unittest.main()
