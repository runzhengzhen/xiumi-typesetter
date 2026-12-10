"""Validated article model and portable inline-style HTML rendering. Standard library only."""
import copy
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import shutil
from urllib.parse import quote, urlsplit

PACKAGE = Path(__file__).parent
KINDS = {'paragraph', 'heading', 'quote', 'image', 'divider', 'list'}
IMAGE_EXT = {'.png', '.jpg', '.jpeg', '.gif', '.webp'}


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def json_text(value):
    return json.dumps(value, ensure_ascii=False, indent=2) + '\n'


def theme_names():
    return sorted(p.stem for p in (PACKAGE / 'themes').glob('*.json'))


def theme_for(name):
    if name not in theme_names():
        raise ValueError('未知主题：' + str(name))
    return read_json(PACKAGE / 'themes' / (name + '.json'))


def web_url(value):
    p = urlsplit(value)
    if p.scheme != 'https' or not p.hostname or p.username or p.password or any(c.isspace() for c in value):
        raise ValueError('外部图片和链接必须使用无账号密码的 HTTPS URL')
    return value


class ConflictError(ValueError):
    """The saved draft changed after this editor loaded it."""


def asset_source(source):
    if (not isinstance(source, str) or not source.startswith('assets/') or
            '\\' in source or '%' in source or '..' in source.split('/') or
            any(ord(c) < 32 for c in source) or Path(source).suffix.lower() not in IMAGE_EXT):
        raise ValueError('本地图片路径须为 assets/ 下的相对路径')
    return source


def asset_path(workspace, source, require_exists=True):
    asset_source(source)
    root = Path(workspace).resolve()
    path = (root / source).resolve()
    assets = root / 'assets'
    if assets.is_symlink() or root not in assets.resolve().parents or assets.resolve() not in path.parents:
        raise ValueError('图片路径超出素材目录')
    if not require_exists and not path.exists():
        return path
    if not path.is_file():
        raise ValueError('本地图片缺失或格式不支持：' + source)
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError('单张图片不能超过32MB')
    return path


def validate(article, workspace=None, allow_missing=False):
    if not isinstance(article, dict) or article.get('schema_version') != 1:
        raise ValueError('需要 schema_version: 1 的文章对象')
    for key in ('title', 'subtitle', 'byline', 'source'):
        if key in article and not isinstance(article[key], str):
            raise ValueError(key + ' 必须是文字')
    if not article.get('title', '').strip():
        raise ValueError('标题不能为空')
    if len(article['title']) > 300:
        raise ValueError('标题过长（最多300字）')
    theme_for(article.get('theme', 'editorial'))
    blocks = article.get('blocks')
    if not isinstance(blocks, list) or len(blocks) > 1000:
        raise ValueError('blocks须为不超过1000个区块的列表')
    for n, block in enumerate(blocks, 1):
        if (not isinstance(block, dict) or not isinstance(block.get('type'), str)
                or block['type'] not in KINDS):
            raise ValueError('第%d块类型不支持' % n)
        kind = block['type']
        if kind in ('paragraph', 'heading', 'quote') and not isinstance(block.get('text'), str):
            raise ValueError('第%d块缺少text文字' % n)
        if kind == 'list' and (not isinstance(block.get('items'), list) or
                               not all(isinstance(x, str) for x in block['items'])):
            raise ValueError('列表items须为文字列表')
        if kind == 'image':
            src = block.get('src', '')
            if not isinstance(src, str):
                raise ValueError('图片src必须是文字')
            if src.startswith('https://'):
                web_url(src)
            elif workspace is not None:
                asset_path(workspace, src, require_exists=not allow_missing)
            else:
                asset_source(src)
            for k in ('caption', 'alt'):
                if k in block and not isinstance(block[k], str):
                    raise ValueError(k + '必须是文字')
    return article


def inline(text):
    """Only explicit bold/emphasis; arbitrary HTML is displayed as text."""
    escaped = html.escape(text, quote=True)
    escaped = re.sub(r'\*\*([^*\n]+)\*\*', r'<strong>\1</strong>', escaped)
    escaped = re.sub(r'(?<!\*)\*([^*\n]+)\*(?!\*)', r'<em>\1</em>', escaped)
    return escaped.replace('\n', '<br>')


def from_markdown(text, title=None, theme='editorial'):
    blocks, paragraph = [], []
    discovered_title = None
    def flush():
        if paragraph:
            blocks.append({'type': 'paragraph', 'text': '\n'.join(paragraph)})
            paragraph[:] = []
    for line in text.splitlines():
        if not line.strip():
            flush()
        elif line.startswith('# ') and discovered_title is None:
            flush()
            discovered_title = line[2:].strip()
        elif re.match(r'^#{1,6} ', line):
            flush()
            blocks.append({'type': 'heading', 'text': re.sub(r'^#{1,6} ', '', line)})
        elif re.fullmatch(r'!\[([^\]]*)\]\(([^)]+)\)', line.strip()):
            flush()
            m = re.fullmatch(r'!\[([^\]]*)\]\(([^)]+)\)', line.strip())
            blocks.append({'type': 'image', 'src': m[2], 'alt': m[1], 'caption': m[1]})
        elif line.startswith('> '):
            flush()
            blocks.append({'type': 'quote', 'text': line[2:]})
        elif line.strip() == '---':
            flush()
            blocks.append({'type': 'divider'})
        elif line.startswith('- '):
            flush()
            if blocks and blocks[-1]['type'] == 'list':
                blocks[-1]['items'].append(line[2:])
            else:
                blocks.append({'type': 'list', 'items': [line[2:]]})
        else:
            paragraph.append(line)
    flush()
    article = {'schema_version': 1, 'title': title or discovered_title or '未命名文章',
               'subtitle': '', 'byline': '', 'source': '', 'theme': theme, 'blocks': blocks,
               'workflow': {'draft_url': '', 'template_url': '', 'saved': False,
                            'reopened': False, 'full_mobile_preview': False}}
    return validate(article)


def render(article, workspace=None, asset_prefix='', allow_missing=False):
    validate(article, workspace, allow_missing=allow_missing)
    t = theme_for(article.get('theme', 'editorial'))
    accent, ink, muted = t['accent'], t['ink'], t['muted']
    font = '-apple-system,BlinkMacSystemFont,Segoe UI,Microsoft YaHei,sans-serif'
    out = ['<section style="max-width:640px;margin:0 auto;padding:24px 20px;'
           'box-sizing:border-box;background:#fff;color:%s;font-family:%s;'
           'font-size:16px;line-height:1.9;letter-spacing:1px;word-break:break-word;">' % (ink, font)]
    if article.get('subtitle'):
        out.append('<p style="margin:0 0 12px;color:%s;font-size:12px;letter-spacing:3px;">%s</p>' % (accent, inline(article['subtitle'])))
    out.append('<h1 style="margin:0 0 16px;color:%s;font-size:26px;line-height:1.5;font-weight:700;">%s</h1>' % (ink, inline(article['title'])))
    if article.get('byline'):
        out.append('<p style="margin:0 0 28px;font-size:12px;color:%s;">%s</p>' % (muted, inline(article['byline'])))
    for n, b in enumerate(article['blocks'], 1):
        kind = b['type']
        if kind == 'paragraph':
            out.append('<p style="margin:0 0 20px;text-align:justify;">%s</p>' % inline(b['text']))
        elif kind == 'heading':
            out.append('<h2 style="margin:32px 0 20px;padding:0 0 8px;border-bottom:2px solid %s;color:%s;font-size:19px;line-height:1.6;">%s</h2>' % (accent, accent, inline(b['text'])))
        elif kind == 'quote':
            out.append('<blockquote style="margin:24px 0;padding:16px 20px;border-left:3px solid %s;background:%s;color:%s;font-size:15px;">%s</blockquote>' % (accent, t['soft'], ink, inline(b['text'])))
        elif kind == 'divider':
            out.append('<p style="margin:28px 0;text-align:center;color:%s;letter-spacing:8px;">· · ·</p>' % accent)
        elif kind == 'list':
            out.append('<ul style="margin:0 0 24px;padding-left:24px;">%s</ul>' % ''.join('<li style="margin:8px 0;">%s</li>' % inline(x) for x in b['items']))
        elif kind == 'image':
            src = b['src']
            if not src.startswith('https://'):
                src = asset_prefix + quote(src, safe='/')
            out.append('<section style="margin:24px 0;text-align:center;"><img src="%s" alt="%s" style="display:block;width:100%%;height:auto;margin:0 auto;border-radius:4px;">' % (html.escape(src, quote=True), html.escape(b.get('alt', ''), quote=True)))
            if b.get('caption'):
                out.append('<p style="margin:8px 0 0;color:%s;font-size:12px;line-height:1.7;">%s</p>' % (muted, inline(b['caption'])))
            out.append('</section>')
    if article.get('source'):
        out.append('<p style="margin:36px 0 0;padding-top:16px;border-top:1px solid #eee;color:%s;font-size:12px;">%s</p>' % (muted, inline(article['source'])))
    out.append('</section>')
    return '\n'.join(out)


def document(fragment, title):
    return '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>%s</title><body style="margin:0;background:#f3f3f3;">%s</body></html>' % (html.escape(title), fragment)


def report(article, workspace, allow_missing=False):
    validate(article, workspace, allow_missing=allow_missing)
    images = [b['src'] for b in article['blocks'] if b['type'] == 'image']
    local = [s for s in images if not s.startswith('https://')]
    missing = [s for s in local if not asset_path(workspace, s, require_exists=False).is_file()]
    return {'title': article['title'], 'block_count': len(article['blocks']), 'image_count': len(images),
            'missing_images': missing,
            'local_images_need_upload': local, 'saved_to_xiumi': False,
            'warnings': (['缺图：' + '、'.join(missing) + '。可继续编辑和保存，补图后再导出或复制。'] if missing else []) +
                        (['本地图片需在秀米上传并替换，复制HTML不会上传原图。'] if local else []) +
                        ['通用HTML复制后需在秀米预览核对；既有原生模板请使用Skill原组件编辑。']}


def article_digest(workspace):
    return hashlib.sha256((Path(workspace) / 'article.json').read_bytes()).hexdigest()


def save_article(workspace, article, expected_digest=None):
    root = Path(workspace).resolve()
    validate(article, root, allow_missing=True)
    path = root / 'article.json'
    if path.is_symlink() or (root / 'revisions').is_symlink():
        raise ValueError('稿件和历史目录不能是符号链接')
    if expected_digest is not None and (not path.exists() or article_digest(root) != expected_digest):
        raise ConflictError('稿件已被其他窗口或程序修改。请先保留当前文字，再重新载入对比；未覆盖磁盘稿件。')
    article = copy.deepcopy(article)
    if path.exists():
        previous_article = read_json(path)
        content = lambda a: {k: v for k, v in a.items() if k != 'workflow'}
        if content(article) != content(previous_article):
            workflow = article.get('workflow')
            if isinstance(workflow, dict):
                for key in ('saved', 'reopened', 'full_mobile_preview'):
                    workflow[key] = False
    revisions = root / 'revisions'
    revisions.mkdir(exist_ok=True)
    if path.exists():
        previous = path.read_bytes()
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        revision = revisions / (stamp + '-' + hashlib.sha256(previous).hexdigest()[:10] + '.json')
        with revision.open('xb') as f:
            f.write(previous)
    temp = root / '.article.json.tmp'
    if temp.is_symlink():
        raise ValueError('临时文件不能是符号链接')
    temp.write_text(json_text(article), encoding='utf-8')
    temp.replace(path)
    return article_digest(root)


def revision_path(workspace, name):
    root = Path(workspace).resolve()
    if not isinstance(name, str) or Path(name).name != name or not name.endswith('.json'):
        raise ValueError('请选择revisions中的JSON文件名')
    folder = root / 'revisions'
    path = folder / name
    if folder.is_symlink() or path.is_symlink() or not path.is_file():
        raise ValueError('历史版本不存在或不是普通文件')
    return path


def revisions(workspace):
    folder = Path(workspace) / 'revisions'
    if folder.is_symlink():
        raise ValueError('历史目录不能是符号链接')
    return [{'name': p.name, 'title': read_json(p).get('title', ''), 'bytes': p.stat().st_size}
            for p in sorted(folder.glob('*.json'), reverse=True) if not p.is_symlink()]


def restore_article(workspace, name, expected_digest=None):
    article = read_json(revision_path(workspace, name))
    # Restoring preserves the current draft as another revision before replacement.
    save_article(workspace, article, expected_digest=expected_digest)
    return read_json(Path(workspace) / 'article.json')


def export(workspace, article):
    root = Path(workspace).resolve()
    result = report(article, root)
    output = root / 'out'
    if output.is_symlink():
        raise ValueError('输出目录不能是符号链接')
    output.mkdir(exist_ok=True)
    # Every build is self-contained and retained; out/article.html is the latest copy.
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    build = output / ('build-' + stamp)
    build.mkdir()
    portable = copy.deepcopy(article)
    for block in portable['blocks']:
        if block['type'] == 'image' and not block['src'].startswith('https://'):
            original = asset_path(root, block['src'])
            digest = hashlib.sha256(original.read_bytes()).hexdigest()
            name = digest + original.suffix.lower()
            for parent in (output, build):
                folder = parent / 'assets'
                if folder.is_symlink():
                    raise ValueError('导出素材目录不能是符号链接')
                folder.mkdir(exist_ok=True)
                dest = folder / name
                if dest.is_symlink():
                    raise ValueError('导出素材文件不能是符号链接')
                if not dest.exists():
                    shutil.copyfile(str(original), str(dest))
                elif hashlib.sha256(dest.read_bytes()).hexdigest() != digest:
                    raise ValueError('已有导出素材内容被修改，未覆盖')
            block['src'] = 'assets/' + name
    fragment = render(portable)
    result['export_directory'] = str(build)
    result['portable_local_assets'] = True
    outputs = {'article.html': document(fragment, article['title']), 'fragment.html': fragment,
               'report.json': json_text(result)}
    for parent in (build, output):
        for name, value in outputs.items():
            target = parent / name
            if target.is_symlink():
                raise ValueError('输出文件不能是符号链接')
            target.write_text(value, encoding='utf-8')
    return result
