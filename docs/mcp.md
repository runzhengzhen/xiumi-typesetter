# 本地 MCP 与 Photoshop 接入

## 稿件 MCP：项目自带，可直接运行

安装本项目后，先用 `xiumi init /path/to/my-article` 创建独立稿件，再把 [配置示例](../integrations/mcp.example.json) 中两处路径改成自己的绝对路径。也可手动运行：

```sh
xiumi-mcp --workspace /path/to/my-article
# 等价入口
xiumi mcp --workspace /path/to/my-article
```

这是标准输入输出的 JSON-RPC MCP 服务，启动后等待客户端消息。没有HTTP端口、账号托管或秀米私有API，不要用浏览器打开。Python标准库实现，无需API Key。

| 工具 | 行为 |
| --- | --- |
| `read_article` | 读取当前稿、digest与缺图检查 |
| `list_themes` | 列出三套本地主题 |
| `save_article` | 保存本地稿，保留旧版；必须传载入时的expected_digest |
| `build_article` | 导出已保存稿和本地图片，保留独立build |
| `list_revisions` / `restore_revision` | 查看或恢复旧稿，恢复同样校验digest |
| `create_cover_template` | 在工作区新子目录生成双版式Photoshop脚本与参数 |

`create_cover_template` 的参数是 `directory`（相对子目录）、`period`（`both`、`上`或`下`）、可选 `title`、`subtitle`、`font`。只生成JSX，不会启动PS。其他工具的输入模式由 `tools/list` 提供。服务只处理指定工作区，不执行Shell、不联网、不上传照片、不发布稿件。客户端是否允许本地修改由使用者配置；给Agent接入工具并不代表授权它读取电脑上的全部文件。

协议采用UTF-8、一行一个JSON消息；支持初始化、ping、工具列表及调用。通知不返回响应；单条输入上限2MiB。适用于本地单用户稿件，不支持公网部署。digest阻止基于旧版本的覆盖，不提供多个独立进程同时写盘的事务锁。

## Photoshop：第三方 MCP，单独安装

可选上游项目为 [@alisaitteke/photoshop-mcp](https://www.npmjs.com/package/@alisaitteke/photoshop-mcp)，MIT许可；Photoshop及其许可由使用者准备。本项目没有复制或打包上游源码、node_modules、Adobe程序、字体或个人配置。

在自己的独立接入目录安装固定版本（Node 18+），然后修改 [Photoshop MCP配置](../integrations/photoshop/mcp.example.json)：

```sh
mkdir photoshop-integration
cd photoshop-integration
npm init -y
npm install --save-exact @alisaitteke/photoshop-mcp@1.7.38
```

标准MCP通道由上游服务提供。工具名、应用发现与系统支持以安装版本的实际 `tools/list` 和上游文档为准，不能套用其他版本参数。接入后先执行只读检查，确认Photoshop版本及文档数量，再对新建的合成示例执行脚本。不要直接重跑含人物照片或旧输出路径的历史脚本。

## macOS 包内执行器：可复现的备用通道

本仓库提供原创 [bridge.mjs](../integrations/photoshop/bridge.mjs)，调用已安装1.7.38包的 `MacOSExecutor`，无需复制私人驱动。它与标准MCP连接是两个通道，执行器成功不代表MCP已连接。先检查：

```sh
node integrations/photoshop/bridge.mjs doctor \
  --package-dir /path/to/photoshop-integration \
  --app-name 'Adobe Photoshop 2021' \
  --app-path '/path/to/Adobe Photoshop 2021.app'
```

doctor只返回应用版本和文档数量，不读取文档标题。执行明确指定的JSX：

```sh
node integrations/photoshop/bridge.mjs run \
  --package-dir /path/to/photoshop-integration \
  --app-name 'Adobe Photoshop 2021' \
  --app-path '/path/to/Adobe Photoshop 2021.app' \
  --jsx /path/to/templates/upper.jsx
```

脚本可能弹出输出目录选择框。运行前检查代码与目标文件；bridge不会沙箱隔离任意JSX。模板脚本只创建新文档，拒绝同名输出，恢复原标尺单位、对话框设置与活动文档；无其他文档时暂降生成期间的历史状态数，结束恢复。系统可能要求本地自动化权限。2026-12-10执行器已连通Photoshop 2021（22.4.2）；完整模板执行结果另见发行包回执。跨版本与标准MCP连接须在实际环境另行检查。

本次上／下篇PSD均完成生成、重新打开、10个原生文字层及2000×2905尺寸核验，并逐份目视检查预览。低磁盘空间可能导致Photoshop拒绝填充或使用文字工具；本次在无文档打开时重启PS后成功，没有删除用户文件。该结果不保证其他机器具备足够暂存空间。
