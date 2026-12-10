# 文章格式 v1

每篇稿件一个独立目录：`article.json`、`assets/`；保存后有`revisions/`，导出后有`out/`。目录放在源码仓库外或已忽略的workspaces中。

```json
{
  "schema_version": 1,
  "title": "文章标题",
  "subtitle": "栏目",
  "byline": "已确认的作者与日期",
  "source": "来源说明",
  "theme": "editorial",
  "blocks": [
    {"type": "heading", "text": "一、小标题"},
    {"type": "paragraph", "text": "正文支持**粗体**和*斜体*。"},
    {"type": "image", "src": "assets/photo.jpg", "alt": "画面说明", "caption": "图注"},
    {"type": "quote", "text": "引用原文"},
    {"type": "list", "items": ["第一项", "第二项"]},
    {"type": "divider"}
  ],
  "workflow": {"draft_url": "", "template_url": "", "saved": false, "reopened": false, "full_mobile_preview": false}
}
```

主题为editorial、youth、warm。普通内容都经过HTML转义，暂不接收自定义HTML或CSS。正文换行保留；列表每行一项。图片只接受assets内PNG/JPEG/GIF/WebP相对路径或HTTPS地址；不接收SVG、file、data、javascript URL或向外跳转的符号链接。本地文件单张最大32MB，浏览器导入最大16MB。

workflow用于外部Agent记录人工/工具核验，不由本地保存自动设置。`saved_to_xiumi: false`是本地导出报告的固定能力说明，表示该工具没有进行线上保存；不能拿它覆盖真实草稿的另行验收证据。

Markdown支持首个`# 标题`、其余标题、空行分段、独占一行的`![图注](assets/photo.jpg)`、引用、无序列表、`---`、粗体和斜体。暂不支持表格、代码高亮、脚注、行内链接的富文本转换或Word解析；这些内容会按普通文字保留。`import-markdown`不替你搬图片，创建后将图片复制到目标assets，运行check会报告缺图。

## 版本与导出（0.1.1）

缺图时允许保存、启动和预览，check/build及复制必须先补图。内容改变后workflow的saved/reopened/full_mobile_preview重置为false；这不会改变真实线上草稿。网页保存带载入版本哈希，磁盘变化返回409，不覆盖。修改中发出的保存请求只覆盖发送时的版本，之后输入仍显示未保存。

每次build生成独立out/build-时间戳目录，同时更新out的HTML入口；所有导出目录含assets中按内容哈希命名的图片。移动整个目录可独立阅读，HTTPS图片仍依赖远端。历史稿见revisions，history列出、restore恢复并保留当前稿。
