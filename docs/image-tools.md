# 本地图片工具

安装可选依赖：`python -m pip install -e '.[images]'`。输出路径须是尚不存在的新目录，并位于输入图片和字体目录之外。以下命令都不上传文件、不改原图。用各模块`--help`查看完整参数。

```sh
# 无额外文字的手账双图；--alternate 切换装饰变化
python -m xiumi_typesetter.images.photo_scrapbook first.jpg second.jpg --output workspaces/card

# 完整前景＋模糊背景，可选标题和页尾；字体文件自行提供
python -m xiumi_typesetter.images.photo_panels first.jpg second.jpg \
  --font /path/to/your-font.ttf --output workspaces/panel

# 横方封面、可编辑SVG和PSD，--line恰好四次
python -m xiumi_typesetter.images.editorial_cover scene.jpg \
  --line '栏目' --line '主标题' --line '副标题' --line '期数' \
  --font-medium /path/to/your-font.ttf --font-bold /path/to/your-bold-font.ttf \
  --output workspaces/cover

# RGBA图层自底向上写入PSD
python -m xiumi_typesetter.images.layered_psd background.png portrait.png lettering.png \
  --output workspaces/layers
```

SVG图片自包含，文字仍可编辑但字体未嵌入，PNG和SVG在阴影和字体度量上可能略有差异。PSD导出是通用图层文件，不代表所有编辑器效果一致；在目标软件检查。封面可使用`--cutouts`传入已抠好的人像；工具不含云抠图、人脸编辑、Photoshop安装或自动去手势接口。

输出manifest记录原图来源和哈希，供个人本地复查，不应连同私人照片提交到公开仓库。默认颜色只是通用示例，具体品牌色卡和字体由使用者提供。
