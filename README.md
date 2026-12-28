# Toki AI Photo Editor · 时光 AI 修图

> 一张照片，一份构思，一份能复查的修图记录。

Toki 是一套 AI 辅助的照片调色与选稿工具。AI 或编辑者先读图，提出希望改善的光色关系，再用可复现的曲线、色彩和蒙版做试稿。代码核验像素、文件与审核记录。选哪一稿仍需要实际看图。

比如，窗边人像的脸有点暗，先看衣领、手和窗框的明暗顺序。如果抬亮整个人后衣料先发白，可以退回整体稿，只给背光处试一条曲线。关掉这个局部再看一次。原片更自然就留原片。

## 从哪里开始

| 想做的事 | 入口 |
| --- | --- |
| 按照片给美图参数和裁剪预览 | [从原图裁出小于 1 MB 的构图参考](photo-tools/phone/构图参考.md) · [逐图判断与反馈](photo-tools/skills/film-room/直接给美图参数.md) · [12 张原片的不同取舍](photo-tools/skills/film-room/美图场景核对.md) · [整理单张建议](photo-tools/phone/直接给参数.md) |
| 为美图秀秀生成、校验一整段参数 | [字段和用法](photo-tools/phone/美图参数.md) · [按照片调色](photo-tools/skills/film-room/美图秀秀.md) · [实机核对边界](photo-tools/phone/美图实机核对.md) |
| 复核美图参数的同图试验 | [结果和反例](photo-tools/research/practice/meitu/README.md) · [前 900 张](photo-tools/research/practice/meitu/index.md) · [补测 300 张](photo-tools/research/practice/meitu/transfer/index.md) · [1,200 张离线查阅页](photo-tools/research/practice/meitu/meitu-book.html) · [单段导出](photo-tools/research/practice/meitu/records.md) |
| 对照 Adobe、Lightroom 和美图的调色项 | [哪些设置能沿用](photo-tools/research/practice/meitu/lightroom/controls.md) · [高光实测](photo-tools/research/practice/meitu/lightroom/whites.md) · [另 300 张同图比较](photo-tools/research/practice/meitu/lightroom/README.md) · [可操作色卡与逐图笔记](photo-tools/research/practice/meitu/lightroom/study.html) |
| 单独测试全局底稿的选择 | [600 张同题试验](photo-tools/research/practice/selection/README.md) · [逐张查理由与参数](photo-tools/research/practice/selection/index.md) |
| 查练前稿为何更常入选，核对两批新题 | [结论与实际改动](photo-tools/research/practice/decisions.md) · [300 张首测](photo-tools/research/practice/blind/README.md) · [180 张追测](photo-tools/research/practice/relight/README.md) |
| 查某一张图的思路、参数和反例 | [按题材查 179 张和 130 张](photo-tools/research/practice/recheck/index.md) · [1,389 条离线复盘](photo-tools/research/practice/reader/README.md) |
| 参考 iPhone 调节项，用另一软件局部微调 | [试稿、实测与边界](photo-tools/phone/README.md) · [完整参数表](photo-tools/phone/settings.cjs) |
| 导入一张照片，查看每步参数 | [离线入口与操作日志](sites/film-room/desk/journal.md) |
| 检查一层究竟改到了哪里 | [实际变化图和保护区检查](sites/film-room/desk/journal.md#锁稿前确认实际作用位置) · [检查程序](sites/film-room/desk/inspect.cjs) |
| 先判断一张图该怎么调 | [逐图工作流](sites/film-room/desk/per-photo.md) · [光色判断](sites/film-room/desk/light.md) |
| 做整体稿和局部稿 | [原像素调色](sites/film-room/desk/proof.md) · [显影器](sites/film-room/desk/proof.cjs) |
| 比较成片、保护人物细节 | [五审清单](sites/film-room/desk/review.md) · [审片工作台](sites/film-room/desk/README.md) |
| 了解上传、对比和领取 | [时光暗房](sites/film-room/README.md) |
| 查场景和工具的反例 | [修图 Skill](photo-tools/skills/film-room/SKILL.md) · [方法与案例](photo-tools/research/README.md) |
| 复查 540 张留出题与选稿失误 | [换位结果](photo-tools/research/practice/review.md) · [逆光难例](photo-tools/research/practice/backlight.md) · [局部层实测](photo-tools/research/practice/layer-examples.json) |
| 复盘一处局部为什么被撤回 | [门窗与墙面](photo-tools/research/practice/Q.md) · [逐步参数](photo-tools/research/practice/Q-examples.json) |

## 本地验证

使用 Node.js 24 和 Python 3.12。以下命令适用于 macOS 或 Linux，在仓库根目录执行。

```sh
python3 -m venv .venv
. .venv/bin/activate
python3 -m pip install -r requirements.txt
npm ci
npm test
```

测试使用合成色块、临时文件、内存数据库和研究文字记录。会核对 sRGB / Display P3、蒙版、像素回读、相同展示画面、五次审片、分块传输、翻页和工单过期，也会重算盲评及检查逐图索引。无需照片、模型密钥或在线服务。代码库没有研究图像，完整的像素回放需有合法取得的相同研究原图。

## 设计取舍

- **原片优先**　先整体，后局部。允许有力的明暗变化，保留本来成立的夜色、雾气和反光。适度日式胶片感只是一种审美取向。
- **人物保持原貌**　调色不做磨皮、变形、生成式填补、背景虚化或添加颗粒。全尺寸试稿使用单帧 8 位 RGB JPEG / PNG，自动校正方向并保留原 ICC。RAW、HDR 和特殊色彩配置另走受色彩管理的流程。
- **同一文件通过五审**　先做匿名比较，再看视线与光色、原尺寸材质、导出回读，最后对照最初构思。改动结果必须重审。测试通过只能说明程序执行了相应检查。
- **隐私与发布**　仓库不附照片、在线站点地址、工单、部署配置或第三方图库。不要把实拍照片或逐张私有记录提交到 Git。站点接收上传后只入队，发布需要独立授权。

这里提供工作流、实现与研究方法。项目不包含训练权重，也不会自行调用外部 AI 服务。
