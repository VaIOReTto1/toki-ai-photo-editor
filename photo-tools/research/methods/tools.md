# AI 修图经验怎么变成单张决定

资料核对日为 2026-12-26。这里把工具说明、摄影师对自己照片的选择、本地要做的试验分开写。原厂教学了解开关和依赖，作者文章看怎样发现问题。功能存在不能证明它更美。以下没有把网上的参数当成我们的操作记录。38 项来源的原题、链接和局限另见 [tools.jsonl](tools.jsonl)。

## 开始前要认清底片

**先记录第一眼吸引人的东西，再追问是谁把它做亮的。** Adobe Adaptive 对阴影中的前景、人物和食物会有不同处理，部分改动在配置文件内部完成，界面滑杆仍然可处于中性位。这个例子能解释为什么不同起点不宜只比较滑杆。没有找到过去私人照片使用该配置的记录，不能把此前的发白直接归因于它。[Florian Kainz、Marc Levoy、Lars Jebe · W01](https://blog.adobe.com/en/publish/2024/10/14/the-adobe-adaptive-profile) 官方把适配相机的 Camera Matching 和随内容变的 Adaptive 分列，后者面向 RAW，不建议叠加 Auto。[Adobe · W02](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/image-tone-color.html)

- 拍摄意图已经留在富士 JPEG 上时，先看现有肤色、暗部和高光转折。另有 RAF 时，保留一份同机直出或已知相机配置作比较。X RAW STUDIO 需要通过 USB 连接同型号的相机，当前没有机身参与，不能宣称还原特定机内模拟。[FUJIFILM · W35](https://www.fujifilm-x.com/global/stories/fujifilm-x-raw-studio-features-users-guide/)
- 目标是保住暖灯时，把白平衡单独当成一个实验。Capture One 的 Match Look 里 Normalize 负责曝光和白平衡；调 Impact 即使调到该版本下限 40%，也不会减弱这两个选项。Smart Adjustments 可只选一项，并作用于背景层。若参考片只是树影层次好，先只学阴影关系，别连外墙的光色一起搬过来。[Capture One · W19](https://support.captureone.com/hc/en-us/articles/22188770298269-Match-Look-Tool) [Capture One · W20](https://support.captureone.com/hc/en-us/articles/7129920998045-Smart-Adjustments)
- iPhone「照片」可逐项调整曝光、鲜明度和高光，并用按钮和原片比较。把用户满意的版本拆成「脸的暗侧仍暖、衣料有明暗起伏、房间保持通透」等可比关系。本地曲线是显示编码值，不能把鲜明度的数值写成 EV 或曲线抬升量。[Apple · W36](https://support.apple.com/guide/iphone/edit-photos-and-videos-iphb08064d57/27/ios/27)

## 决定工具的先后

**图像依赖与审美判断分两条记录。** 选择一份输入渲染，按所用程序核实其依赖，再做整体和局部。ACR、Lightroom 和 Classic 的推荐顺序包含 HDR 决策、需要时的去噪与细节、镜头信息及几何、自适应配置、全局、蒙版等。仅采用委托内的步骤，跳过生成、移物、修脸、虚化等。试裁只比较构图，保留原幅；若真的更改上游步骤，重算受影响的选区。[Adobe · W03](https://helpx.adobe.com/camera-raw/desktop/ai-and-generative-features/ai-edit-status.html) Glyn Dewis 演示上游像素改变后，旧配置与遮罩会一起失效。查看 AI Edit Status，逐项更新并重新判断，比盲按全部更新更容易发现损伤。[Glyn Dewis · W04](https://www.adobe.com/us/learn/lightroom-cc/web/lightroom-ai-order-of-operations)

**降噪会改变观察。** 先留一份没有降噪的局部。新版 Classic 的 Denoise 支持清单含 JPEG、HEIF、X-Trans 等，Raw Details 仍只适用于 Bayer 和 X-Trans 马赛克 RAW。机内已强降噪的照片再做一次可能收益很小。以安装版本为准，不能用旧教程的界面来推断现在的格式限制。[Adobe · W26](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/enhance-details.html) Eric Chan 展示了星点色彩、树枝和改动后的暗部。完成后要复核阴影和清晰度。他也提到加颗粒的替代做法，本项目遇到蜡感优先撤掉过强处理，保留真实颗粒。[Eric Chan · W27](https://blog.adobe.com/en/publish/2023/04/18/denoise-demystified)

**三类纹理必须各看一处。** 暗处均匀墙面判断彩噪，衣料或猫毛判断单根连续纹理，灯边或天际线判断双边和光晕。Alan Dyer 以星轨与地面、广域细星和望远镜小目标三类单帧比较，专门抹净夜空的工具可能也抹掉地景；仅作 2022 年版本的测试设计参考。[Alan Dyer · W32](https://amazingsky.net/2022/11/15/testing-noise-reduction-programs-for-astrophotography/) DxO 记录高 ISO 下可能产生原本不存在的图案，建议尝试基础方式，镜头修正还需原始信息。[DxO · W28](https://support.dxo.com/hc/en-us/articles/17269874891805-After-noise-reduction-has-been-applied-my-images-seem-oversharpened-and-appear-to-contain-artifacts) [DxO · W29](https://support.dxo.com/hc/en-us/articles/6760504541085-Why-should-I-use-unedited-images-Why-RAW) Topaz 的去噪 Strength 和细节锐化 Detail 要拆开审查，另有自动选脸恢复，暗房不用该恢复功能。[Topaz Labs · W30](https://docs.topazlabs.com/photo-ai/user-guides/remove-noise-from-an-image) [Topaz Labs · W31](https://docs.topazlabs.com/photo-ai/user-guides/recover-faces-in-an-image) 实际练习全程禁磨皮、重绘、纹理替换。小图缺少真实毛孔和细纹，单凭它不能判定实图细节合格。

## 窗光、白衣与背光人物

**先找到竞争的亮面。** Scott Kelby 一张棚拍里，衣服与手臂比脸更亮，渐变自下而上，抵达嘴边时透明。他试了曝光 −0.48 EV、高光 −17，并指出两侧背景也会变暗。另一次左窗光落在人上，右后墙过亮；他从右上角向围巾拉渐变，降曝光与白色，发现外套头发也暗了，再从渐变里减去主体。[Scott Kelby · W08](https://lightroomkillertips.com/quick-portrait-lighting-fix/) [Scott Kelby · W09](https://lightroomkillertips.com/great-trick-for-balancing-lighting-using-lightrooms-new-masking-feature/) 他希望脸最亮，这一目标不适用于雪景、剪影或现场灯为视觉中心的照片。

**此处的对照。** 固定底稿 A，B 只收白袖或右墙。只有在面部暗侧确实丢失有意义的反差时，C 才试暗侧，永远保护额头、衣领和天空边缘。先问 B 是否已满足需求。对照窗边细发、衣襟到背景的亮度顺序、袖口纹理及相邻桌面。若只是隔出一圈轮廓或面部像多打一盏灯，就退 B 或 A。可以完全不需要人物选区。

**自动选择有偏差。** Gibson 的玻利维亚市集照片里，自动主体漏了手和小包，他用对象补选。阿根廷盐湖两辆车，主体误收铁塔又漏掉黄车的一部分，于是重建两个独立对象，分别压蓝车曝光、提黄车阴影。这比沿着错误大选区加力更有用。[Andrew S. Gibson · W11](https://www.creative-photographer.com/select-objects-lightroom-classic/) Adobe 与 Capture One 都允许自动选区后再手工细化。Capture One 的 AI Masking 按原图分析，多人可能被一起选入。记录蒙版来源、补减、受影响部位和漏选，不能把几何椭圆写作 AI 语义选区。[Adobe · W05](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/masking.html) [Capture One · W16](https://support.captureone.com/hc/en-us/articles/14055231933853-AI-Masking)

## 风景、建筑与局部层

1. **主角在灯塔，最亮处却是水边石头。** Glyn Dewis 独立保留天空、山石、建筑、水四个蒙版，前景石头降曝光，水面降高光，并逐层开关复核。判断路径比他调了多少清晰度更重要。我们会先试减掉干扰，若主塔已立起来，保留其原光。雾、落雨和远景不追求每个面都清晰。[Glyn Dewis · W06](https://www.adobe.com/learn/lightroom-cc/web/ai-masking-for-landscape-photos)
2. **走廊与穹顶。** Scott Kelby 从上、下和两侧给室内做渐变，使光线更均匀。若深处拱顶的明暗让人愿意往里看，就只照顾台阶。Gibson 的黑白村屋展示天空、远山、外墙分开后回调旧层，B&W 中的色温能改变灰阶，不把黑白做法直接搬回彩色。[Scott Kelby · W10](https://lightroomkillertips.com/a-simple-lightroom-masking-technique-im-using-a-lot-these-days/) [Andrew S. Gibson · W12](https://www.creative-photographer.com/how-to-use-masks-creatively-with-black-and-white-photos/)
3. **亮度和空间要同时成立。** 先用区域限制竞争的亮面，再限定亮度，必要时减掉邻物。Matiash 说明加减、反选、交集组合，也允许只做局部。Photoshop Blend If 通过拆分滑块建立渐变过渡，需区分取当前层或下方层。此处的实现使用原始输入的亮度范围，不冒充在 Photoshop 点过按钮。[Brian Matiash · W07](https://petapixel.com/2021/10/27/how-to-leverage-lightrooms-new-masking-tools-in-your-workflow/) [Adobe · W15](https://helpx.adobe.com/photoshop/desktop/create-manage-layers/apply-layer-effects/use-advanced-blending-options.html)
4. **边界和内部需要不同保护。** Capture One 的 Luma Range 以白裙和牙齿为例，仅亮度分不开两处。Refine 可修理细发或天际线，高噪低反差时可试 Feather。darktable 的 tone equalizer 用引导蒙版，让同一受光面内部的小差异尽量共同移动，边界不能一起糊掉。回看亮袖中央、褶皱与周围。若褶皱间距还在但起伏消失，少压这段曲线或改控位置；若山脊留黑线，先看边界两侧各开了哪些层。[Capture One · W17](https://support.captureone.com/hc/en-us/articles/360002622897-Editing-the-Luma-Range-Mask) [Capture One · W18](https://support.captureone.com/hc/en-us/articles/360002623297-Refining-the-mask-edge) [darktable · W21](https://docs.darktable.org/usermanual/5.8/en/module-reference/processing-modules/tone-equalizer/)

## 颜色比对避免误判

- Seán Duggan 让草色更有分别，却把偏振天空中不匀的蓝调得更接近。后者先选天，再取深浅之间的蓝，向左收颜色差异。真实云影和水气应保留。显示范围复核蓝衣、车身、玻璃有没有被连带改动。示例中对皮肤的操作不纳入本项目。[Seán Duggan · W13](https://www.adobe.com/learn/lightroom-cc/web/precise-color-adjustments) [Adobe · W14](https://helpx.adobe.com/lightroom/web/edit-photos/apply-effects/adjust-color.html)
- Vicky Pham 的明亮食物图先处理盘下投影，再动暖度、自然饱和和食物质感。[Vicky Pham · W33](https://vickypham.com/blog/how-i-edit-my-food-photography-images-in-adobe-lightroom/) 蒸笼里的虾饺则先看白瓷与半透明面皮能否分开。若竹木已经金黄，就靠白盘附近的明暗对照区分，不给食物连盘加橙。桥的阴影和球场的鲜色也需要不同决定，Ron Timehin 与 Flora Metayer 展示了分开看曲线、几何和混色器的做法。[Ron Timehin、Flora Metayer / Adobe UK · W34](https://blog.adobe.com/en/publish/2018/03/28/lightroomstories-top-editing-tips-from-photographers-ron-timehin-flora-metayer)
- 导出前对照原文件和输出配置。Lightroom 可把 HDR 编辑保存在带增益图的 JPEG 中，相同文件在 SDR 环境可能呈现不同。先在同一颜色环境复看原幅与缩图，再定位是输出色域、缩放还是调色偏差。P3 图先做正规转换才能评估 sRGB 结果，不直接换标签。[Adobe · W37](https://helpx.adobe.com/lightroom/desktop/edit-photos/hdr-output.html) [Adobe · W38](https://helpx.adobe.com/lightroom-classic/desktop/workspace/color-management.html)

## 怎么记录才足以找出错在哪一步

- Lightroom Classic 的 History 记动作，Snapshots 保留关键状态，软打样可检查目标和显示器的色域限制。darktable 的执行管线有独立顺序，旁车可存处理历史与版本，压缩历史会合并同一模块的多次调整。[Adobe · W25](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/develop-module-options.html) [darktable · W22](https://docs.darktable.org/usermanual/5.8/en/darkroom/pixelpipe/the-pixelpipe-and-module-order/) [darktable · W23](https://docs.darktable.org/usermanual/5.8/en/overview/sidecar-files/sidecar/) [darktable · W24](https://docs.darktable.org/usermanual/5.8/en/module-reference/utility-modules/lighttable/history-stack/)
- 每次留输入身份和实际解释、工具和版本、干预前后的完整参数、蒙版坐标系与权重、预览步骤、回退与最终结果。操作序号表示何时做决定。若引擎是从源图以多层相对权重一起计算，必须标成共同合成，不能把它描述为重复给上一张 JPEG 加光。
- 在练习里先只看原图和整体试稿，再单独决定局部，留无局部稿和挑选结果；锁好后才看参考。复修另开记录，区分盲修和已经看过答案。原来的练习只按存在的参数还原。没有当时操作记录、不知道专家滑杆时明确留空。
- **本地边界。** 此云端核实 darktable-cli 5.0.1、RawTherapee 5.11、独立 vips 8.16.1、ExifTool 13.25、Sharp 0.35.5。darktable 上述资料按 5.8 手册作原理参考。当前练习调用本地原像素调色工具，没有在云端替照片套 Adobe、Capture One、DxO 或 Topaz 的效果。
