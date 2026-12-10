# 本地工具

本机需先安装秀米排版机。无安装环境时提供源码仓库安装步骤，不编造已有命令。可在源码目录执行 `python -m pip install -e .`。

```sh
xiumi init ./workspaces/我的推文 --title '我的推文' --theme editorial
xiumi serve ./workspaces/我的推文
xiumi check ./workspaces/我的推文
xiumi build ./workspaces/我的推文
```

`init` 不覆盖已有目录。正文写入article.json或在本地工作台修改；图片放在该目录assets内，src填写assets/相对路径或HTTPS图床URL。除显式HTTPS图片加载外，工作台不请求外部服务。`check`验证本地结构和文件存在，不代验秀米线上保存。`build`生成out/article.html、fragment.html和report.json，不写入秀米。

Markdown子集支持首个一级标题、标题、段落、独占一行的图片、引用、无序列表、分隔线及行内粗体／斜体。没有实现完整CommonMark、Word导入或任意网页采集，不可承诺自动无损导入。原稿另留副本。

工作台的复制按钮写HTML和纯文本到剪贴板，供用户粘贴进秀米；本地图片URL不向秀米自动上传。需上传原图，替换对应图块；HTTPS图片也要检查远端防盗链和发布后可访问性。既有原生组件、动图背景、特殊交互用原模板流程，不从通用HTML强行覆盖。

## 恢复与完整导出

缺图仍可启动和保存，check/build要求素材齐全。build生成out及各次独立build目录，含本地图片；移动整个目录可阅读，外链仍依赖网络。`xiumi history <稿件目录>`列出旧稿，`xiumi restore <稿件目录> <历史JSON文件名>`恢复前先保留当前稿。网页可载入旧稿到编辑区，保存后才替换磁盘。多窗口版本冲突时报错，先保留内容再对比。改稿后原先的线上验收标记失效，须重新核验。
