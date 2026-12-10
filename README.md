<div align="center">

# 秀米排版机

**把原稿、照片和排版经验，变成一篇可以继续编辑的秀米推文。**

[![Test](https://github.com/runzhengzhen/xiumi-typesetter/actions/workflows/test.yml/badge.svg)](https://github.com/runzhengzhen/xiumi-typesetter/actions/workflows/test.yml)
![Python 3.8+](https://img.shields.io/badge/Python-3.8%2B-3776AB)
[![License: Source Visible](https://img.shields.io/badge/License-Source%20Visible-665489)](LICENSE)

本地排版工作台 · AI 排版 Skill · MCP 服务 · Photoshop 双版式模板

</div>

秀米排版机来自真实公众号排版实践：正文必须完整，模板要保留，图片不能误裁，封面要反复改，点了保存还要重新打开确认。这里把这些方法和通用代码整理为一个可复用项目；个人稿件、照片、聊天、账号和品牌母版留在使用者自己的电脑。

**源码公开可见，当前版本不是开源软件。** 自 v0.2.1 起，主项目采用 [Xiumi Typesetter Source-Visible License 1.0](LICENSE)：可查看代码及保留副本供私人阅读；运行、修改、商用、再分发或提供在线服务须事先取得作者书面授权，非商业用途也不自动获准。可通过 [GitHub Issue](https://github.com/runzhengzhen/xiumi-typesetter/issues) 联系作者询问授权。GitHub 平台本身授予的查看和站内 Fork 权利不受此声明限制。旧 MIT 版本及明确标注的 MIT 组件保留原许可，详见[授权范围](docs/privacy-and-license.md)。

![本地工作台与合成示例](docs/workbench.png)

## 四种用法

| 需要做什么 | 使用方式 | 产出 |
| --- | --- | --- |
| 从原稿排一篇新图文 | 本地工作台：编辑区块、导入图片、切换主题、手机预览、复制富文本 | 内联样式HTML、检查报告、本地版本历史 |
| 沿用已有秀米模板，保留字体和装饰 | 给AI安装Skill，通过当前环境实际提供的浏览器工具编辑原组件 | 秀米原生可编辑草稿，保存并重开核验 |
| 做照片底板、手账配图和封面 | 可选本地图片工具、Photoshop模板脚本 | PNG、可编辑SVG、分层PSD与来源清单 |
| 给Agent接上本地排版工具 | 项目自带stdio MCP服务 | 读稿、带版本校验的保存、导出、历史恢复、封面脚本生成 |

**当前是 v0.2.2，本地核心和MCP服务无需依赖、无需API Key。** 本地工具不会直接登录或写入秀米。复制后在秀米粘贴并复核；本地图片需上传到秀米后替换。原生模板自动编辑依赖你给AI提供的浏览器工具和已登录会话，项目没有秀米私有API或一键发布接口。与秀米官方无隶属关系。

旧发行包、旧标签及旧提交历史已撤下，仅由维护者私有备份。本公开仓库从当前源码快照重新建档；这不追溯撤销旧许可证已经授予的权利。

## 五分钟开始（取得使用授权后）

以下安装、运行、修改和接入步骤面向作者及已获相应书面授权的使用者；公开这些操作说明不构成额外许可。

需要 Python 3.8+ 和 Git，支持 macOS、Windows、Linux。Windows 可将 `python3` 换成 `py` 或 `python`。

```sh
git clone https://github.com/runzhengzhen/xiumi-typesetter.git
cd xiumi-typesetter
python3 -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -e .
python scripts/demo.py
```

打开终端显示的 `http://127.0.0.1:8765`。示例会先复制到独立工作目录，随意改，不覆盖仓库里的原示例。工作台可添加/删除/上下移动区块，选择本地图片，编辑标题、图注和正文，实时切换三套主题。图片导入仅复制到本地稿件的 `assets/`，不上传任何服务。

缺图时仍能打开工作台、预览文字并保存，补齐素材后再复制或导出。编辑支持撤销／重做；保存稿件后，旧版保留在 `revisions/`。多标签页或外部程序改动了磁盘稿件时，会阻止旧窗口覆盖。点“导出HTML”生成 `out/article.html`、`out/fragment.html` 与 `out/report.json`，本地图片复制到 `out/assets/`。每次还保留独立 `out/build-时间戳/`，移动整个build目录即可阅读；HTTPS外链图片仍需联网。点“复制到秀米”后粘贴到秀米编辑区，上传替换本地图片，再手机预览、保存和重开核验。浏览器禁止剪贴板写入时，可手动选中预览内容复制。

### 排自己的推文

```sh
xiumi init ./workspaces/我的推文 --title '这次的标题' --theme youth
xiumi serve ./workspaces/我的推文
# 或从Markdown创建新目录
xiumi import-markdown ./examples/article.md ./workspaces/从原稿开始
xiumi check ./workspaces/我的推文
xiumi build ./workspaces/我的推文
```

也可以直接编辑 `article.json`；结构见[文章格式](docs/article-format.md)。Markdown支持子集，不承诺完整CommonMark、Word导入或任意网页的自动无损采集。

### 恢复旧稿

网页侧栏可载入历史稿到编辑区，保存才替换当前文件；恢复前的稿件也会保留。命令行同样支持：

```sh
xiumi history ./workspaces/我的推文
xiumi restore ./workspaces/我的推文 <history列出的JSON文件名>
```

### 让AI按原模板排

```sh
xiumi install-skill
```

默认安装到当前Codex的Skills目录；不覆盖已有同名Skill。更新时运行 `xiumi install-skill --update`，旧Skill完整备份到Skills目录的 `.xiumi-typesetter-backups/` 后再安装。其他兼容Agent可用 `--directory` 指定自己的Skills父目录。Skill源码位于 [src/xiumi_typesetter/skill](src/xiumi_typesetter/skill)。安装后重启或刷新Agent的技能列表，按实际环境提供浏览器编辑能力。

可以这样说：

> 使用「秀米排版机」Skill，把我提供的完整稿件和原图排进这个秀米模板。字体、字号、字距、颜色及固定装饰沿用原模板，另存为新草稿；全篇手机预览，保存后重新打开核验。缺少的署名或素材单独列出。

AI不应只给排版建议，也不应拿通用HTML覆盖你指定的原生组件。没有浏览器控制工具时，停在本地可交付文件，并明确说明。工作细节见[排版工作流](docs/workflow.md)。

### 接入MCP与生成Photoshop模板

```sh
xiumi-mcp --workspace /path/to/my-article
xiumi cover-template ./my-new-templates --period both \
  --title '把故事写在路上' --subtitle '交流 · 观察 · 成长'
```

MCP是本地stdio服务，等待Agent客户端连接；7个工具覆盖读稿、保存、历史恢复、导出与封面脚本。接入示例及Photoshop第三方MCP配置见 [MCP接入](docs/mcp.md)，不是秀米在线API。

封面脚本每套生成**上横2000×900＋下方2000×2000，中间5px**的组合PSD；“上篇／下篇”另生成两套。运行JSX需Photoshop，文字保留原生编辑层，横方封面分别导出。结构、检查方法及预制文件说明见 [Photoshop模板](docs/photoshop-templates.md)。模板源代码、参数、MCP桥接脚本与规范均公开，Photoshop程序与字体另行准备。

### 复用规范与记录

[排版规范](docs/standards.md)整理文字保留、信息行、组件对齐、人物占比、修图和保存复核方法。[templates](templates)提供可复制到本地稿件的需求单、样式基准、图片对应表和交付状态表。学院年级默认不加装饰性 `【】`，当前用户指定的样式优先；不会自动清洗正文。

### 本地图片工具（可选）

```sh
python -m pip install -e '.[images]'
python -m xiumi_typesetter.images.photo_scrapbook \
  ./examples/demo/assets/reading-1.png ./examples/demo/assets/reading-2.png \
  --output ./workspaces/photo-card
```

照片前景完整保留，输出PNG和自包含SVG，原图不变。更多双图、封面、PSD命令见[图片工具](docs/image-tools.md)。字体与品牌素材由使用者自行提供，仓库不附带个人字体或学校模板。已有Photoshop MCP时，Skill另含精细修图接续方法，先检查实际接口，不内置或自动安装PS。

## 内容与版本留在本地

项目不读取微信数据库、不采集聊天、不管理登录信息、不发消息，不发布或同步公众号。工作台仅监听本机地址，不提供公网部署模式；加载你主动设置的HTTPS图片时，浏览器会访问对应图床。没有遥测、在线AI调用或内置付费服务。

`workspaces/`、`private/`、导出和版本目录默认不入Git。公开目录从空目录构建，只含通用代码、提炼的方法和原创合成示例；不由个人历史档案直接改名发布。[资料边界与许可证](docs/privacy-and-license.md)说明了复制、字体、素材及扫描的范围。发布或获授权贡献前运行 `python scripts/check_public_tree.py`，并人工确认新增图片的来源；扫描不能代替授权判断。

## 开发与反馈

以下检查面向维护者及获授权开发者。欢迎报告问题；修改代码及提交补丁须先取得相应书面授权，见[参与说明](CONTRIBUTING.md)。

```sh
python -m unittest discover -s tests -v
python scripts/check_public_tree.py
```

核心测试覆盖内容保留、HTML转义、路径边界、缺图编辑、可搬迁导出、版本恢复、跨窗口防覆盖，以及真实本地HTTP的图片导入、渲染、保存和导出；另有stdio MCP初始化与工具调用、异常恢复及封面CLI拒绝覆盖测试。CI覆盖三个系统和两版Python；浏览器与秀米线上兼容性以实际检查为准，不把本地测试当成线上已保存。欢迎在Issue中提供**脱敏、最小复现**，参见[贡献说明](CONTRIBUTING.md)。

[源码可见许可证](LICENSE)，不属于开源许可证。旧版本、合成示例、历史 Photoshop 模板及可选图片工具的 MIT 授权范围见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
