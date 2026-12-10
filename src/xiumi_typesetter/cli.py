import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import shutil
import sys

from . import __version__
from .core import PACKAGE, export, from_markdown, json_text, read_json, report, restore_article, revisions, theme_names


def main(argv=None):
    parser = argparse.ArgumentParser(description='秀米排版机：本地排版、预览、导出与AI模板排版Skill')
    parser.add_argument('--version', action='version', version=__version__)
    sub = parser.add_subparsers(dest='command', required=True)
    new = sub.add_parser('init', help='新建独立稿件目录，不覆盖已有目录')
    new.add_argument('workspace')
    new.add_argument('--title', default='我的第一篇推文')
    new.add_argument('--theme', choices=theme_names(), default='editorial')
    md = sub.add_parser('import-markdown', help='从Markdown新建稿件，图片请复制到assets目录')
    md.add_argument('source')
    md.add_argument('workspace')
    md.add_argument('--theme', choices=theme_names(), default='editorial')
    for name, help_text in [('check', '检查本地文章与配图'), ('build', '导出内联样式HTML与检查报告'),
                            ('serve', '启动本地排版工作台')]:
        p = sub.add_parser(name, help=help_text)
        p.add_argument('workspace')
        if name == 'serve':
            p.add_argument('--port', type=int, default=8765)
    install = sub.add_parser('install-skill', help='安装AI排版Skill，不覆盖已有技能')
    install.add_argument('--directory', help='Skills父目录，默认使用CODEX_HOME/skills或~/.codex/skills')
    install.add_argument('--update', action='store_true', help='先备份旧Skill，再安装当前版本')
    history = sub.add_parser('history', help='列出旧稿版本')
    history.add_argument('workspace')
    restore = sub.add_parser('restore', help='恢复指定旧稿，恢复前保留当前稿')
    restore.add_argument('workspace')
    restore.add_argument('revision', help='history列出的JSON文件名')
    cover = sub.add_parser('cover-template', help='生成原生可编辑PSD的Photoshop脚本与横方双版式参数')
    cover.add_argument('output', help='新的输出目录')
    cover.add_argument('--period', choices=['both', '上', '下'], default='both')
    cover.add_argument('--title')
    cover.add_argument('--subtitle')
    cover.add_argument('--font', help='使用者已安装字体的PostScript名称')
    mcp = sub.add_parser('mcp', help='启动指定本地稿件的stdio MCP服务')
    mcp.add_argument('--workspace', required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'mcp':
            from .mcp_server import main as mcp_main
            return mcp_main(['--workspace', args.workspace])
        if args.command == 'cover-template':
            from .covers import create_template
            print(json_text(create_template(args.output, args.period, args.title, args.subtitle, args.font)), end='')
            return
        if args.command == 'install-skill':
            base = Path(args.directory).expanduser() if args.directory else Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex'))) / 'skills'
            target = base / 'xiumi-typesetter'
            if target.is_symlink():
                raise ValueError('已有Skill是符号链接，请在其维护项目中更新')
            if target.exists() and not args.update:
                raise ValueError('Skill已存在，未覆盖；使用--update先备份再更新：' + str(target))
            base.mkdir(parents=True, exist_ok=True)
            backup = None
            if target.exists():
                stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
                backup = base / '.xiumi-typesetter-backups' / stamp / 'xiumi-typesetter'
                backup.parent.mkdir(parents=True)
                target.rename(backup)
            try:
                shutil.copytree(str(PACKAGE / 'skill'), str(target))
            except OSError:
                if backup and not target.exists():
                    backup.rename(target)
                raise
            print('已安装Skill：' + str(target))
            if backup:
                print('旧版完整备份：' + str(backup))
            return
        root = Path(args.workspace).expanduser().resolve()
        if args.command in ('init', 'import-markdown'):
            if args.command == 'init':
                article = from_markdown('## 从这里开始\n\n把你的正文放在这里。\n\n> 保留原始内容，让排版服务于阅读。', title=args.title, theme=args.theme)
            else:
                article = from_markdown(Path(args.source).read_text(encoding='utf-8-sig'), theme=args.theme)
            root.mkdir(parents=True, exist_ok=False)
            (root / 'assets').mkdir()
            # Markdown may reference images not copied yet. check/build will report them.
            (root / 'article.json').write_text(json_text(article), encoding='utf-8')
            (root / '样式基准.md').write_text('# 原模板样式基准\n\n按实际模板记录字体、字号、字距、行距、颜色、外层对齐、图片宽度和页首页尾；通用主题不等同原生模板。\n', encoding='utf-8')
            print(str(root))
        elif args.command in ('check', 'build'):
            article = read_json(root / 'article.json')
            result = export(root, article) if args.command == 'build' else report(article, root)
            print(json_text(result), end='')
        elif args.command == 'serve':
            from .server import serve
            serve(root, args.port)
        elif args.command == 'history':
            print(json_text(revisions(root)), end='')
        elif args.command == 'restore':
            restored = restore_article(root, args.revision)
            print('已恢复：%s；恢复前的稿件已留存到revisions。' % restored['title'])
    except (ValueError, OSError, TypeError) as exc:
        parser.exit(1, str(exc) + '\n')


if __name__ == '__main__':
    main()
