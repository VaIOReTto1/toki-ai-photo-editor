# 从 iPhone「照片」的调整意图到独立的底稿

**先分清参考的来源。** 有委托人认可的 iPhone 已调文件时，保留它的画面和色彩作为底稿。没有这份文件时，15 项建议可以表达希望调整的方向。云端的 Photo Studio 可以分别控制这些项目，也能记录实参。没有证据表明它能按手机数值重现 Apple 的颜色、明暗或细节。

[15 项调节判断与七类场景反例](调节判断.md)

## 如何选工具

| 路径 | 已查到或实测的能力 | 适用边界 |
| --- | --- | --- |
| [Apple 照片](https://support.apple.com/zh-cn/guide/iphone/iphb08064d57/ios) | 原生编辑可调节、回退。[Mac 的说明](https://support.apple.com/zh-cn/guide/photos/pht806aea6a6/mac)也解释了鲜明度对暗部、亮部和对比的联动 | 保留实际结果，使用已渲染的当前版本。检查文件没有回退到未修改原片。[共享选项](https://support.apple.com/zh-cn/guide/iphone/iphf28f17237/ios)里的格式转换与是否带编辑历史是两个问题 |
| [PhotoKit](https://developer.apple.com/documentation/photokit/editing-asset-content) 和 [Core Image](https://developer.apple.com/documentation/coreimage/cihighlightshadowadjust) | Apple 公开了对原始或当前资源、应用调整信息的处理，也有高光阴影等独立滤镜 | 没有找到把完整的照片 App 数值传入并返回同一渲染的公开 Linux 接口。不能从某个滤镜的名字推断整套处理等价 |
| [Photo Studio](https://github.com/moinulshdu/PhotoStudio/tree/2f8207ec3c2152b2ad78e06254618b3d750703c4) | 已离线运行原项目 WebGL2 引擎，15 项单测均有输出变化。可按本张意图分别设值，保存实际渲染参数 | 这里仅接入不带 HDR 的常规 sRGB 8 位 RGB JPEG/PNG。带增益图、P3 全局、HEIC、RAW 等另走色彩管理路径 |
| [iOS Photo Editor](https://github.com/liquador57/iOS-Photo-Editor) · [Raspy](https://github.com/RashP07/raspy) · [PhotoTune](https://www.joedesigns.com/phototune) | 查阅了 Windows、网页和 Mac 的相似工具 | 同名或同范围不足以证明同效果。后者有 macOS 与机型要求。没有在这些产品上完成同图实机验证 |
| [libvips](https://www.libvips.org/API/8.17/method.Image.ifthenelse.html) | 已跑通独立 CLI 的灰度蒙版混合。检查所有零权重像素，逐像素复算过渡带 | 默认无需局部增强。有明确干扰才尝试。[darktable 画笔与参数蒙版](https://docs.darktable.org/usermanual/development/en/darkroom/masking-and-blending/masks/drawn-and-parametric/)可辅助规划区域，额外显影需另记版本、操作并独立检验，不视为已自动接入 |

### 确认苹果输出的版本

[PhotoKit 的 current](https://developer.apple.com/documentation/photos/phimagerequestoptionsversion/current) 表示反映现有编辑的当前图像。[original](https://developer.apple.com/documentation/photos/phimagerequestoptionsversion/original) 请求的是原始版本。选择当前结果可以保留苹果实际渲染过的画面，但不能凭一串建议值产生尚未渲染的同图。苹果允许获取上一版与已调版，也不表示第三方实现了原生引擎。

若本来就有经确认的手机稿，先查看导出文件中先前的调整是否仍在。对比原图里能辨认的高光、肤色和阴影边缘，确认构图、方向、分辨率和色彩配置。[Mac 照片导出说明](https://support.apple.com/zh-cn/guide/photos/pht6e157c5f/mac)列出格式和尺寸选项。优先保留原有颜色、全尺寸。无损 PNG 可以避免新增的有损压缩，无法找回上一版已丢掉的纹理，也无法等价装下所有 HDR 信息。截屏和编辑描述文件均不可充当整幅底稿。

### 每张照片的读图顺序

1. 写下原片最想保留的关系，例如眼镜后眼神与侧脸的层次、衣物比皮肤亮多少、墙面有无现场反光。预想手机大小第一眼会落在哪里，原大最怕失去哪种纹理。光源、脸和背景没有固定的提亮顺序。
2. 先把适合本张的建议写为 15 项手机表。明确需要哪一段变亮、哪种颜色要保持、会不会误伤相邻亮面。鲜明度会同时牵动多个方向。已有手机稿时复看它是否已经解决问题，禁止二次套全局。
3. 没有手机稿时，先用最少的实参试出光比。先分开看鲜明度和高光对高亮区域的影响，再看阴影与黑点，最后处理颜色和细节。不要复制全套整数。对原片和两个有不同理由的整体稿换位试选。两个方向都没有优势就留原片。未完成试选不向任一稿预支局部改进。
4. 留下仍能说清的一个问题。比如亮袖与脸争抢，先看压袖是否损伤织纹。把肤色、眼镜和发丝放进保护区，核查蒙版边沿与视线，不要把肤色范围直接当人物。对已选底稿只做局部的开关对照。画面没有更好、边缘露痕、颜色分离或纹理损伤时退回底稿。
5. 依照[逐步日志](../../sites/film-room/desk/journal.md)和[原有五审](../../sites/film-room/desk/review.md)，从第一眼到原大、色彩、实际导出和最初预期逐项检查。零蒙版的精确不变指无损候选，JPEG 导出还要另看。上述诊断不能代替五审。

## 一组可以复查的反例

合成 512×192 灰阶、色片和纹理，共 98,304 像素。[实测摘要](measurements.json)保留了 21 次运行的输入、输出摘要、环境与数值。包括两次中性输出、15 个单项及 4 个附加测试。下表为固定位置的绿通道，行内均为 Photo Studio 实参。

| 调整 | 灰 48 | 灰 128 | 灰 180 | 灰 220 | 白 255 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 两次归零 | 48 | 128 | 180 | 220 | 255 |
| 鲜明度 +32 | 54 | 129 | 174 | 200 | 226 |
| 高光 −40 | 48 | 126 | 155 | 161 | 173 |
| 上两项再加阴影 +40 | 72 | 128 | **150** | **147** | 154 |
| 单独改为鲜明度 +14、高光 −7、阴影 +24 | 59 | 128 | 173 | 202 | 229 |

倒数第二行把较亮的色块压到了较暗色块下方。最后一行用于检验诊断能区分两种组合，没有选它做预设。试稿前用同一数值阶梯检查三通道的整体调子，任一通道从先前峰值回落超过 1 级即退回。检查时暂时排除随位置变化的晕影及三项邻域滤镜，避免把角落变暗误判成灰阶倒置。该检查也不保证白色层次足够，要看真实照片。

这次测试图中，平坦区域相邻像素的平均绝对差由 6.46 变到锐度 +32 的 10.26、清晰度 +32 的 8.25、噪点消除 +32 的 4.96。先检查真实材质，不能靠降噪后再拉锐度恢复已抹掉的细节。两次归零都逐字节等于输入。经全局、选稿、局部的集成测试中，24,768 个蒙版外像素逐通道无变化，48,768 个过渡像素的混合误差不超过 1 级。另用带 sRGB 与 Display P3 的测试块核实独立局部路径。不含任何手机实机数据。

### 同样的灰，在不同背景上会变成什么

Apple 的 [2019 技术说明第 13–14 页](https://www.apple.com/id/privacy/docs/Photos_Tech_Brief_Sept_2019.pdf#page=13)记载，当时的鲜明度和阴影会在图像不同位置分别判断。文中举例将画面划为 31×31 的区域，分析各处直方图和调子。该历史说明不能代替当前系统实测。Photo Studio 也会参考周围环境。它的[渲染代码](https://github.com/moinulshdu/PhotoStudio/blob/2f8207ec3c2152b2ad78e06254618b3d750703c4/docs/js/shaders.js#L342-L347)在决定高光和阴影影响时，结合当前像素和较大范围的模糊亮度。两者实现与分区可能不同。

用[独立测试程序](surround.cjs)在 768×768 画面上放九块灰色。下面只看灰度 128 的一行，三列的背景分别为 24、128、232。表内为中心处的绿通道。[完整结果](surround.json)包括 3 个尺寸、7 种组合和中心、内缘、外缘、远背景四处数值。

| Photo Studio 操作 | 边长 8 像素 | 边长 48 像素 | 边长 144 像素 |
| --- | --- | --- | --- |
| 归零 | 128 / 128 / 128 | 128 / 128 / 128 | 128 / 128 / 128 |
| 曝光 +0.35 EV | 143 / 143 / 143 | 143 / 143 / 143 | 143 / 143 / 143 |
| 鲜明度 +32 | 139 / 129 / 122 | 130 / 129 / 129 | 129 / 129 / 129 |
| 阴影 +32 | 147 / 128 / 128 | 129 / 128 / 128 | 128 / 128 / 128 |
| 鲜明度 +32、高光 −40、阴影 +40 | 167 / 128 / 100 | 129 / 128 / 126 | 128 / 128 / 128 |

最后一组在 144 像素灰块的中心没有差别，而靠近边界的内侧变成 138 / 128 / 118。均值看似平稳，窄反光与边缘仍可能发生明显变化。若发丝旁出现光圈、袖口发灰或眼镜周围亮暗分界变硬，先分别关闭鲜明度和高光，比较同一处的内缘、外缘与内部，检查原有轮廓有没有被改变。不要先加一层降噪掩盖。必要时退回上一份底稿，另开局部方案。大面积云层仍要复查中心是否有层次。这里的数值只描述本软件下的合成色块，没有量过 Apple 成片。

### 哪些数值不能抄

见上游[滑杆定义](https://github.com/moinulshdu/PhotoStudio/blob/2f8207ec3c2152b2ad78e06254618b3d750703c4/docs/js/settings.js#L49-L76)、[参数联动](https://github.com/moinulshdu/PhotoStudio/blob/2f8207ec3c2152b2ad78e06254618b3d750703c4/docs/js/params.js#L31-L46)、[像素变换](https://github.com/moinulshdu/PhotoStudio/blob/2f8207ec3c2152b2ad78e06254618b3d750703c4/docs/js/shaders.js#L343-L357)与[晕影方向](https://github.com/moinulshdu/PhotoStudio/blob/2f8207ec3c2152b2ad78e06254618b3d750703c4/docs/js/shaders.js#L443-L448)。

- 曝光用软件的 EV，范围 −5 至 +5，步进 0.01。禁止把 iOS 整数直接当 EV。亮度与曝光分开。黑点用 `blackPoint`，不替换成 `blacks`。
- 设 `x = 鲜明度 / 100`，`b = x × (1 + x²)`。软件把 `0.12b` 加入对比、`−0.45b` 加入高光、`0.5b` 加入阴影、`0.1b` 加入亮度。这是该版本的实现。不能据此推算 Apple 的内部权重。
- 自然饱和度对应 Vibrance，清晰度选择 Definition。界面输入约定正晕影压暗四角，传给本软件时反号。手填的 `studio` 和最终传入的 `controls` 都记录。滤镜与裁切另外处理，不能悄悄忽略请求。
- 机内图、Apple 当前渲染、同画面的一次未调导出、软件候选要分清。要比较同效，先核对同一帧、编辑基线、设备与系统版本、方向、裁幅、色域和 HDR。联动效果按单项、组合、留出场景分开盲看，检查目标与保护区域。用原机显示时还要固定屏幕条件。没有同帧实机对照时只写“近似试稿”。

## 离线使用

从仓库根按[工作台说明](../../sites/film-room/desk/README.md)完成依赖、单张离线导入和构思确认，`D` 指这一张的限时目录。不要把单张文件、参数或蒙版提交到 Git。可选渲染依赖是 Playwright、支持 WebGL2 浮点缓冲的 Chromium 和独立 vips CLI。只查表不用装这些。项目测试环境为 Playwright 1.62.1、Chromium 156、vips 8.16.1。可以设置 `STUDIO_CHROMIUM` 和 `TOKI_VIPS` 指向相应可执行文件。

```sh
npm ci
npm install --no-save --package-lock=false playwright@1.62.1
# 没有系统 Chromium 时安装匹配版本
npx playwright install chromium
P=photo-tools/phone
node "$P/studio.cjs" install
node "$P/probe.cjs" > "$P/.local/new-measurements.json"
node "$P/surround.cjs" > "$P/.local/new-surround.json"
TOKI_WEBGL=1 TOKI_VIPS="$(command -v vips)" node --test "$P"/*.test.cjs
```

安装仅请求锁定的上游公开文件与许可证，并核对摘要。渲染不访问编辑器网站，不读取浏览器账户，使用离线的新上下文。表格与基础测试无须下载引擎。默认 `npm run test:phone` 不运行真实 WebGL 及外部 vips 测试，需按上面命令启用。`studio.lock.json` 锁定上游版本和每个文件。驱动差异可能影响某些读数。

### 仅需手机建议

```sh
node "$P/settings.cjs" > "$D/first.phone.json"
# 在该张配方填写 name、ios、filter、aspect。多张时每张一份
node "$P/settings.cjs" "$D/first.phone.json"
```

多个文件按参数顺序并列表达。正值写 +，0 显示 0，滤镜与裁剪比例必填。默认留原幅，含原始宽高 `pixels` 时自动报告比例。模板中的 0 仅为待填写项。

### 只有原片，试做独立全局稿

```sh
node "$P/room.cjs" init "$D" morning
# 填写 morning.phone.json 的手机建议 ios、独立实参 studio、名称 name、意图 reason、取舍 translation
node "$P/room.cjs" global "$D" morning
```

仅支持 `filter=无` 和 `aspect=原幅` 的这条路径。未标记的普通 RGB 依照工作台的色彩判断显式记录假设。原大不缩图，纹理尺寸或内存不够就停。每次均保留原配方，失败也保留试值，改稿另取名。另一个方向有理由才做。存在两个全局选项时，按[换位试选](../../sites/film-room/desk/journal.md#局部前先定底稿)执行 `node sites/film-room/desk/compare.cjs base "$D" morning.png other.png`，两次独立观察后再决定。该路径的局部入口要求两次选择相同，若平手或方向相反就回看分歧，不擅自决定。

### 只在已选底稿上试局部

```sh
# 二选一。已有用户认可的 iPhone 成片作为本张输入时
node "$P/room.cjs" init-apple "$D" region
# 或者，在工作台两次选中了同一张 Photo Studio 全局稿或原片时
node "$P/room.cjs" init-local "$D" region "$SHEET_BASENAME"
# 填写 region.phone.json 并核对实际蒙版
node "$P/room.cjs" local "$D" region
```

`SHEET_BASENAME` 是首次换位试选图的文件名。手机稿入口只用本工作目录中的 `original`。如果手机确认稿只是同目录的参考文件，需要将它作为新输入，单独核对画幅、方向和预期。入口打印输入的摘要前缀、像素和色彩空间，便于核实。不会自动替换原片或从旁边的参考文件套用设置。需在 `basis.confirmation` 记录来源与已确认的效果。确认是人工记录，不能自动证明设备来源。两条路径都需写 `reason`、`area`、`protect`、`mask` 和 `options`。蒙版放在同一张目录，使用不带色彩标签、正向、同尺寸的单通道 8 位灰度 PNG。0 严格保护，255 作用完整，过渡按权重混合。`options` 支持[显影器](../../sites/film-room/desk/proof.md)的单调曲线、色彩浓度和 RGB 平衡。以已选稿为基准算备选色，再用 libvips 的 `ifthenelse --blend` 合成。没有收益就留底稿，不能拿局部稿再充当全局稿。

只在本张目录内生成不可覆盖的无损候选及 `.steps.json`。全局为同一次引擎渲染，日志含实际组合、联动量、灰阶检测和变化统计，不伪造依次拖动滑杆的过程。局部记录继承所选底稿的调整，绑定原件、构思、蒙版、软件版本和输出摘要。保留、退回与五审结论另记。工具没有发布能力。

### 如果有同帧 iPhone 实际结果，怎样查偏差

可选的 [reference.cjs](reference.cjs) 只比较。实际渲染应来自同一原始版本、相同构图，关闭额外自动编辑、滤镜与裁切影响。逐张确认设备与系统、是否为 SDR、导出方式、方向和至少两处对应边缘是否对齐。来自其他日期或相似机位的图只能做风格参考。缺实机图时跳过。

```sh
node "$P/reference.cjs" init "$D" morning
# 审查 morning.match.json，填入同一目录下的实机导出文件名、实际数值和核对记录
node "$P/reference.cjs" measure "$D" morning
```

操作者需把自动带出的手机建议逐项核对为实际使用值，再设置 `confirmed=true`。该核对不能自动证明图片来源或配准。拒绝不同尺寸或不同 ICC 的文件，不重采样来凑同帧。以实机图为参照，对原片和候选分别报告各区域绝对明度差、带方向的色偏、最大通道差 95 分位数与近似像素数。整图偏差可以互相抵消，必须再看原先定好的三处。两份解码 RGB 相同仅指这次输入，不能证明引擎等价。没有审美总分和自动放行。

实机可直接作底稿时优先走 `init-apple`，无需为比较专门再调一遍。验证程序只访问限时目录，独立日志保存本次手机实际值与原先的建议。日常私照值一律留在工作台。

### 分开审查阶调损失与真实选区变化

- 反转检查仍只拦截灰阶反向超过 1 级的试稿。另看 `check.ranges` 内 R、G、B 三列。记录 0 到 48、180 到 220、220 到 255 的输出跨度以及两端连续纯黑、纯白的输入级数，包含端点。平坦区不会触发反转。例如软件高光 +32 在这张灰阶测试条上，R、G、B 三个通道的最右 47 级（209 到 255）都变成了 255。对应的[检查用例](integration.test.cjs)检验亮部合并的现象，具体级数可能随显卡实现略有差别。先看受影响的亮衣、肤色、云和光源。如果重要纹理合并，单独减弱造成压缩的调整，换一个全局底稿再看。允许点光源里原来就存在的纯白。不能用固定阈值代替看图。
- 已经在构思中圈定目标、参照和保护区时，`observations` 记录本步前后在相同位置的明暗、色差、端点、原有明暗带间距和相邻像素差。每步的明暗带以该步输入分组。先看两块之间的相对变化，再放大核实纹理。原先没有取样区就明确记录未设置，不能事后挑一块好看的来充数。值是原色彩空间编码的 8 位读数，不是 EV 或肉眼评分。
- 局部步骤只认 `report` 和 `observations` 为实际合成结果。`unmaskedTrialStats` 描述尚未套蒙版时的试算，不能用它描述最终影响范围。零权重区必须逐像素未变。确认稿不需局部时直接保留，不以做了多少步衡量质量。

### 手绘局部范围并复核

已有单通道 PNG 可以继续使用。需要手画时，先在确认稿上查看正向原大坐标，将一次手画的参数写进该张局部配方。先看生成的灰度图，再试调。此过程不猜人脸，不自动选择高光，手绘范围和颜色、明暗范围取交集。以下仅为 512 × 192 数值板的[测试](integration.test.cjs)，位置和强度没有实拍含义。

```json
{
  "mask": "pick-mask.png",
  "brush": {
    "add": [{"path": [[302,19],[374,125]], "radius": 47, "feather": 26}],
    "protect": [{"path": [[344,98]], "radius": 19, "feather": 6}],
    "mix": 0.55,
    "range": [28,88,216,252],
    "requireZero": true
  }
}
```

在已有的 `pick.phone.json` 里填好底稿、区域、理由、保护对象、试调参数和上面两项。使用其他稿名时把 `pick` 一起更换。

```sh
node "$P/room.cjs" mask "$D" pick
# 查看 pick-mask.png，核对关键细节、软边、误选区域和各观察窗的覆盖量
node "$P/room.cjs" local "$D" pick
```

- [画笔](brush.cjs)在正向全分辨率上工作。左上角像素中心为 `[0,0]`，一个点画圆，多个点画圆头折线。半径包括羽化宽度，均以原大像素为单位。边缘平滑过渡。多条笔画在交叠处取最大权重，不因重复涂抹加重。保护笔画同理，最后乘以保护权重的补数和手填的 `mix`。
- 可选的 `range` 是当前底稿上原色彩空间加权编码亮度的四个位置，从左至右为无作用、全部进入、开始退出、无作用。可选 `hue` 填色相中心、内外半径，单位度。接近中性会淡出。颜色范围不能单独判断肤色或材质。使用保护笔画明确排除相邻区域。
- 避免沿景物抠出亮边，先看蒙版是否穿过头发、反光和同色邻物。若要保证事先标注的保护窗整块完全不受影响，写 `requireZero: true`。该窗缺失或仍有任何选中像素时拒绝生成，不能为了通过检查直接切出硬边矩形。保护窗与目标有意重叠时不强加这个要求，应放大核对。
- 生成蒙版时不输出调色稿。最终局部处理会重算蒙版并比对文件，记录手绘参数、覆盖量、过渡和实际变动。参数调整要换稿名重新核实。预览蒙版没有给任何候选增加通过五审的资格。
