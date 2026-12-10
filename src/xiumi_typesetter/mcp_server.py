"""Small stdio MCP server for one explicit local workspace. No shell or remote publishing tools."""
import argparse
import json
from pathlib import Path
import sys

from . import __version__
from .core import (article_digest, export, json_text, read_json, report, restore_article,
                   revisions, save_article, theme_for, theme_names)
from .covers import create_template


def object_schema(properties=None, required=None):
    return {'type': 'object', 'properties': properties or {}, 'required': required or [], 'additionalProperties': False}


TEXT = {'type': 'string'}
TOOLS = [
    {'name': 'read_article', 'description': '读取指定工作区的稿件、版本哈希和缺图检查，不访问其他目录。', 'inputSchema': object_schema()},
    {'name': 'list_themes', 'description': '列出通用排版主题；不等于秀米原生模板样式。', 'inputSchema': object_schema()},
    {'name': 'save_article', 'description': '保存本地稿件并保留旧版；必须传read_article返回的版本哈希。不是线上保存。',
     'inputSchema': object_schema({'article': {'type': 'object'}, 'expected_digest': TEXT}, ['article', 'expected_digest'])},
    {'name': 'build_article', 'description': '导出当前已保存稿件和本地图片为独立HTML目录，不上传秀米。', 'inputSchema': object_schema()},
    {'name': 'list_revisions', 'description': '列出保留的历史版本。', 'inputSchema': object_schema()},
    {'name': 'restore_revision', 'description': '恢复选定旧稿并先保留当前稿；需版本哈希以避免覆盖其他编辑。',
     'inputSchema': object_schema({'name': TEXT, 'expected_digest': TEXT}, ['name', 'expected_digest'])},
    {'name': 'create_cover_template', 'description': '在工作区新子目录生成上横下方、上篇下篇双套Photoshop JSX与参数。不会启动PS，运行JSX后才有原生可编辑PSD。',
     'inputSchema': object_schema({'directory': TEXT, 'period': {'type': 'string', 'enum': ['上', '下', 'both']},
                                   'title': TEXT, 'subtitle': TEXT, 'font': TEXT}, ['directory'])},
]


def local_child(root, name):
    if not isinstance(name, str) or not name or Path(name).is_absolute() or '\\' in name:
        raise ValueError('输出须为工作区内相对子目录')
    path = (root / name).resolve()
    if root not in path.parents or '..' in Path(name).parts:
        raise ValueError('输出不能离开指定工作区')
    return path


def invoke(root, name, arguments):
    root = Path(root).resolve()
    tool = next((t for t in TOOLS if t['name'] == name), None)
    if tool is None:
        raise ValueError('未知工具')
    schema = tool['inputSchema']
    if not isinstance(arguments, dict) or set(arguments) - set(schema['properties']):
        raise ValueError('工具参数包含未知字段')
    if any(k not in arguments for k in schema['required']):
        raise ValueError('缺少必需参数')
    for key, value in arguments.items():
        rule = schema['properties'][key]
        if rule.get('type') == 'string' and not isinstance(value, str):
            raise ValueError(key + '必须是文字')
        if rule.get('type') == 'object' and not isinstance(value, dict):
            raise ValueError(key + '必须是对象')
        if 'enum' in rule and value not in rule['enum']:
            raise ValueError(key + '选项不支持')
    if (root / 'article.json').is_symlink():
        raise ValueError('稿件不能是符号链接')
    if name == 'read_article':
        article = read_json(root / 'article.json')
        return {'article': article, 'digest': article_digest(root), 'report': report(article, root, allow_missing=True)}
    if name == 'list_themes':
        return {n: theme_for(n) for n in theme_names()}
    if name == 'save_article':
        if not isinstance(arguments['expected_digest'], str):
            raise ValueError('expected_digest必须是载入版本哈希')
        return {'digest': save_article(root, arguments['article'], arguments['expected_digest']), 'saved_to_xiumi': False}
    if name == 'build_article':
        return export(root, read_json(root / 'article.json'))
    if name == 'list_revisions':
        return revisions(root)
    if name == 'restore_revision':
        if not isinstance(arguments['expected_digest'], str):
            raise ValueError('expected_digest必须是载入版本哈希')
        article = restore_article(root, arguments['name'], arguments['expected_digest'])
        return {'article': article, 'digest': article_digest(root), 'saved_to_xiumi': False}
    if name == 'create_cover_template':
        options = dict(arguments)
        path = local_child(root, options.pop('directory'))
        return create_template(path, **options)


def handle(root, message):
    if not isinstance(message, dict) or message.get('jsonrpc') != '2.0':
        return {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid Request'}}
    method, ident = message.get('method'), message.get('id')
    if 'id' not in message:
        return None
    try:
        if method == 'initialize':
            supported = ('2024-11-05', '2025-03-26', '2025-06-18', '2025-11-25')
            requested = message.get('params', {}).get('protocolVersion')
            result = {'protocolVersion': requested if requested in supported else '2024-11-05',
                      'capabilities': {'tools': {'listChanged': False}},
                      'serverInfo': {'name': 'xiumi-typesetter', 'version': __version__},
                      'instructions': 'Local workspace only. No Xiumi login, publishing or shell. Preserve source files and verify drafts separately.'}
        elif method == 'ping':
            result = {}
        elif method == 'tools/list':
            result = {'tools': TOOLS}
        elif method == 'tools/call':
            params = message.get('params', {})
            try:
                value = invoke(root, params.get('name'), params.get('arguments', {}))
                result = {'content': [{'type': 'text', 'text': json_text(value)}], 'isError': False}
            except (ValueError, OSError, TypeError) as exc:
                result = {'content': [{'type': 'text', 'text': str(exc)}], 'isError': True}
        else:
            return {'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32601, 'message': 'Method not found'}}
        return {'jsonrpc': '2.0', 'id': ident, 'result': result}
    except (ValueError, TypeError, AttributeError) as exc:
        return {'jsonrpc': '2.0', 'id': ident, 'error': {'code': -32602, 'message': str(exc)}}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True)
    args = parser.parse_args(argv)
    root = Path(args.workspace).expanduser().resolve(strict=True)
    if not (root / 'article.json').is_file() or (root / 'article.json').is_symlink():
        parser.error('需要含普通article.json文件的独立工作区')
    stream = sys.stdin.buffer
    while True:
        line = stream.readline(2 * 1024 * 1024 + 1)
        if not line:
            break
        if len(line) > 2 * 1024 * 1024:
            # Discard the rest of an oversized line before accepting another request.
            while line and not line.endswith(b'\n'):
                line = stream.readline(2 * 1024 * 1024 + 1)
            response = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Request too large'}}
        else:
            try:
                response = handle(root, json.loads(line))
            except (ValueError, UnicodeError):
                response = {'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=True) + '\n')
            sys.stdout.flush()


if __name__ == '__main__':
    main()
