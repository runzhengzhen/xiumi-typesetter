# 本地稿件 MCP

安装 `xiumi-typesetter` 后运行 `xiumi-mcp --workspace /path/to/my-article`。工作区须已有article.json。客户端配置使用真实绝对路径，服务等待标准输入的MCP消息，不提供HTTP地址。

先用 `read_article` 取得完整稿件和digest，修改后用 `save_article` 传完整article及 `expected_digest`。冲突表示其他编辑已保存，先保留待改文字并重新读取对比，不盲目覆盖。`list_revisions`、`restore_revision`可保留当前稿并恢复旧版；恢复也需digest。

`list_themes`列出通用主题，不能代替原生秀米样式基准。`build_article`导出已保存稿与本地图片为独立HTML目录，不上传。`create_cover_template`需要工作区内新相对子目录 `directory`，可选 `period=both|上|下`、title、subtitle、font，生成JSX与参数，不启动PS。

实际参数以tools/list为准。服务不提供Shell、聊天读取、登录托管或发布功能。无可用秀米浏览器接口时交付本地结果并记录待写回；不要把工具返回的本地保存说成秀米已保存。多个独立写入进程仍需由调用方协调。
