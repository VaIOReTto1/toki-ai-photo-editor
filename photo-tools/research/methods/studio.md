# 婚礼、活动与人像的批量后期

**先按人物受到的光分组，再决定哪些参数可以共用。** 一次曝光偏差可能只影响一张，整批同步白平衡或提亮蒙版却可能抹掉整段的暖光和明暗关系。以下基于 2026-12-26 核读的公开文章与产品文档。未接触私人照片，未运行或上传项目。末节为本地试验设计。

## 摄影师在哪一步接手

| 案例及证据性质 | 工作顺序与取舍 |
|---|---|
| Imagen · 婚礼 | Jennifer Weinman 先备份，Photo Mechanic 选片，入 Lightroom 后亲手做约 20 张预览照。她在 Imagen 选个人配置和校直，关闭裁切与主体蒙版。一次 1,300 多张的批处理不到 15 分钟。她通常另花不到 15 分钟复看，再花 10–45 分钟手修。她试过的 Lite 配置则略暖偏绿。[摄影师自述，含推广链接](https://jenniferweinmanphotography.com/imagen-ai-review-save-time-on-editing-in-lightroom/) |
| Aftershoot · 纪实 | Jared Gant 用绿色代表机器候选，一星代表人工终选。普通段落筛绿标，新人肖像取消过滤。编辑每场再标出约 5–10 张交他复核。Owen Billcliffe 则发现低头、慢舞闭眼和大光圈浅景深会被误判，索性自己按时间顺序挑选。[Gant 的操作与推荐奖励披露](https://www.jmgantphotography.com/blog/how-i-use-aftershoot-ai-photo-culling-to-speed-up-my-workflow) [Billcliffe 的 2022 年试用，未复测新版](https://www.owenbweddings.com/aftershoot-wedding-photographers/) |
| Narrative · 多机位 | Ely Roberts 先去重、校时，11,783 张初扫约 35 分钟。他仍倒序逐张初选，三星留下约 2,400 张，再用 Scenes View 比连拍、Close-Ups 查合照，约 2,000 张带个人预设送入 Lightroom Classic，按时间线收尾。[本人自述，品牌大使](https://www.thephotographerguy.com/blog/narrative-select-edit-workflow-review) [厂商补充的同一场数据](https://narrative.so/blog/fastest-way-to-edit-wedding-photos) |
| 活动与家庭肖像 | David Crewe 用混合题材训练 Imagen，再试另一批 800 余张。展会及幕后照合意，人像颜色却偏淡。Patrick Hall 用窗外闪灯模拟夕阳，比较原图、固定预设和 Aftershoot 智能版，在模拟夕阳的照片上只回调了智能版的色温，让画面更暖。[PetaPixel 实测，2022 年](https://petapixel.com/2022/01/11/imagenai-review-is-bulk-artificial-intelligence-editing-finally-here/) [Fstoppers 受邀实测，披露合作](https://fstoppers.com/reviews/batch-edit-your-session-quickly-aftershoot-instant-ai-profiles-713065) |

**如何解读。** Roy Serafin 复查选片后才运行 Aftershoot 个人配置，仍会微调曝光和白平衡。Zach Nichols 发现，Imagen 在室内或深夜遇到不同色温的光同时照向一个人，有时会调错白平衡。两文都有推广链接，节时或满意率均为自述。更有用的验证办法是像 Anete Lusina 一样，与旧婚礼已交付的版本逐场对照，包括 ISO 10,000 的现场光和闪光舞池。建议只在副本重做，保留基准。[Serafin](https://roythephotographer.com/aftershoot-review/) [Nichols](https://www.zachnicholz.com/blog/imagen-ai-review) [Lusina 的复测](https://fstoppers.com/reviews/ai-based-editing-learns-your-style-reviews-imagenai-559393)

## 软件之间实际传了什么

以下以 Lightroom Classic（LrC）和 Capture One（C1）为准。文档说明功能，不能证明成片质量。

- **Imagen → LrC。** 目录项目在服务器处理。点 Review edits in Adobe，三张预览只显示调色，不含附加 AI 工具。下载后在 LrC 检查完整效果。重跑并下载会覆盖旧调整，可在 Catalog Recovery 按下载时间找回操作前的目录备份。厂商明确不支持 C1 目录。[目录回看](https://support.imagen-ai.com/hc/en-us/articles/35247143747741-Review-edits-in-a-Lightroom-Classic-catalog) [重跑限制](https://support.imagen-ai.com/hc/en-us/articles/8496873461533-Choose-AI-Profiles-and-edit-the-project-again) [恢复备份](https://support.imagen-ai.com/hc/en-us/articles/6069715019665-How-Imagen-backs-up-Lightroom-Classic-catalogs) [兼容性说明](https://imagen-ai.com/valuable-tips/best-ai-photo-editing-software-for-lightroom-users-2026/)
- **Aftershoot → LrC 或 C1。** 按集合、机身、评级筛选，选与目录软件相符的专业配置，确认附加选项，再点 Edit，完成后回原软件 Review。C1 目录入口只能编辑。直接读 RAW/JPEG 可选片，但不能调用 C1 训练的专业配置。要用该配置就先选片、再进 C1 目录流程。旧调整会被覆盖。[目录流程](https://support.aftershoot.com/en/articles/17601715-how-to-ai-edit-your-catalogs-in-aftershoot) [C1 分支](https://support.aftershoot.com/en/articles/9189821-capture-one-workflow-with-tab-bar-update)
- **Narrative → LrC 或 C1。** 选片评级后用 Ship + Edit 传到 LrC，多套 AI 预设各有快照。切换会替换当前调整，先给手修版另存快照。从文件读会覆盖目录里的评级和调整，写出则方向相反。到 C1 只能随 XMP 带星级和色标，不能套 AI 预设，标签和拒绝标记也不传。Mac 可直送，Windows 复制照片与 XMP 后导入。[预设与快照](https://help.narrative.so/en/articles/9147856-ship-images-with-an-ai-preset) [读写冲突](https://help.narrative.so/en/articles/7337388-sync-metadata-safely-between-lightroom-classic-and-narrative) [C1 限制](https://help.narrative.so/en/articles/7337389-send-images-from-narrative-to-capture-one)

**一个实测警告。** Phototrend 在 2026 年 11 月测试 Imagen Studio，手动转成黑白的照片送回 Camera Raw 后仍是彩色，只保留了 AI 配置给出的初调。同一测试还发现细发间的灰背景会随主体一起变亮。由此建议先拿单张副本核对往返效果，在最终交付用的软件里手调。[Lehec 的实测与版本限制](https://phototrend.fr/en/2026/11/imagen-ai-review/)

## 校准一段，再逐张找例外

1. **分段和参考。** Jack Harris 按受光选代表照。Eric Ronald 建议在 C1 对受光相似的序列使用 Smart Adjustments。Quentin Décaillet 用自设快捷键逐次调 0.1 档，在同一时段和地点同步白平衡，最后套用不改曝光的预设，再看整版网格。这里仅借操作顺序，保留每个人原有肤色差异。[Harris 的 Lightroom 教程](https://www.jackharrisphoto.com/how-to-batch-edit-wedding-photos-in-lightroom-step-by-step-workflow/) [Ronald 访谈](https://www.captureone.com/blog/how-to-edit-wedding-photos-faster) [Décaillet 实操，后二者由厂商刊登](https://www.captureone.com/blog/7-easy-steps-to-gorgeous-wedding-shots)
2. **限定同步范围。** LrC 用 Shift+R 打开参照视图，拖入并锁定参照照片，核实活动照后只同步勾选项。Match Total Exposures 依据光圈、快门、ISO 运算，因此不能靠它判定闪灯是否回电。C1 的 Set as Reference 可只选曝光或白平衡，结果落在背景层。要复制确切参数则逐项检查 Adjustments Clipboard。[并排参照](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/develop-module-tools.html) [同步、匹配及快照](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/develop-module-options.html) [智能匹配](https://support.captureone.com/hc/en-us/articles/7129920998045-Smart-Adjustments) [选择性复制](https://support.captureone.com/hc/en-us/articles/360002401957-Copy-and-Apply-adjustments-and-layers)
3. **判断问题范围。** 整段同时偏色，先查机身、软件版本和导入路径。Imagen 调配置前可预览至多五张旧片。Aftershoot 的 AI Correction 在预测值上叠加偏移，Fixed Value 把每张都设为指定值，Disabled 让该项不参与调整。仅一张异常就单独退回，避免为异常片改全局配置。[Imagen 排错](https://support.imagen-ai.com/hc/en-us/articles/34211764612381-My-edits-aren-t-as-good-as-they-used-to-be) [Aftershoot 三种调法](https://support.aftershoot.com/en/articles/14700798-how-to-adjust-aftershoot-ai-profiles)

### 从症状决定退回哪一步

下表为结合案例与技术文档的操作建议。Adobe 建议选中性浅灰校白平衡，避开纯白与镜面反光，检查剪切位置和颜色通道，并在 1:1 核实降噪细节。Imagen 也提示磨皮叠加面部修饰会增加过度平滑风险。[颜色、白平衡与剪切](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/image-tone-color.html) [降噪与细节](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/retouch-photos.html) [两种修饰的实际作用](https://support.imagen-ai.com/hc/en-us/articles/38457833737885-Smooth-Skin-vs-Face-Retouch-Which-tool-should-you-use)

| 看到什么 | 怎样核实与回退 |
|---|---|
| 闪光后脸泛白、白衣织纹消失 | 对比同人前后帧，分清灯泡反光与面颊、衣料的新增剪切。先撤主体提亮，再单独回退曝光或白点。若未剪切仍灰白，比较面颊到下颌的明暗过渡，撤销阴影提亮。原片已经丢失的纹理不补造。 |
| 半边脸偏橙、半边偏青 | 按主光方向拆组。以同一人物同一光位核对，不把整场灯色校成中性。全局调整若只改善一侧却损害另一侧，就恢复原色并列入人工复看。 |
| 皮肤像蜡、发边泛光 | 同尺寸对照毛孔、细发、衣料。发丝间灰底随主体变亮就撤蒙版，纹理变糊则撤新增降噪、负清晰度或负纹理。保留原脸型和肤质，禁用磨皮、美白、祛瑕和形变，不增删物体，不靠重锐化补救。 |

## 调整记录和恢复

Lindsay Coulter 用表格记卡号、张数和进度，交付前留卡。建议另记每次调整的原因和撤销位置。LrC 的 History 可追步骤，Snapshots 存关键状态。C1 的 2025 年帮助文档说明当时无专用步骤历史面板，用 Clone Variant 保留调整前的变体，另记版本顺序。[Coulter 访谈](https://shotkit.com/lindsay-coulter-photography-workflow/) [LrC 历史](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/develop-module-options.html) [C1 历史限制](https://support.captureone.com/hc/en-us/articles/360017081157-Is-there-a-history-of-editing-steps) [克隆变体](https://support.captureone.com/hc/en-us/articles/360002533237-Creating-a-copy-of-the-selected-image-Clone-Variant)

- **工作底稿。** 原片只读，目录、旁车和输出各自备份。LrC 恢复时检查 `.lrcat` 和相应 `.lrcat-data`。15.0 起复杂编辑保存到旁车时可能另有 `.acr`，要和 `.xmp` 一并保留。C1 导出原件时包含调整目录，或将适用的 RAW 与设置打包为 EIP。[目录备份](https://helpx.adobe.com/lightroom-classic/desktop/manage-catalogs-and-files/back-catalog.html) [旁车说明](https://helpx.adobe.com/lightroom-classic/desktop/organize-photos-in-lightroom-classic/create-xmp-acr-files.html) [C1 原件及设置](https://support.captureone.com/hc/en-us/articles/360002639978-Exporting-originals)
- **交付副本。** 网页版可另存嵌入 sRGB 的 JPEG，需要高位深中间片时另存 16 位 TIFF。两者都不能还原编辑历史。目录和参数按版本留存，先在独立目录重开一张，比对星级、曝光、色温和导出效果，确认能退回后再批量输出。[Adobe 导出选项](https://helpx.adobe.com/lightroom-classic/desktop/export-photos/export-files-disk-or-cd.html)

## 本地非生成式对照设计，尚未执行

- **样本。** 若有获准素材，从窗光、逆光、直闪、混光各取连续 6 张。每组预先挑 1 张受光典型的照片作参照，其余 5 张留作比较，共 4 张参照、20 张测试。数量仅为小试建议，不估计软件准确率。
- **变量。** 同一解码器、色彩配置和输出尺寸，A 保留基础显影，B 按组只调全局白平衡和曝光，C 从 B 出发，仅对例外逐张以 0.1 EV 步进回调曝光，或单独恢复原白平衡。每次只变一项，禁用局部提亮、纹理与几何改动。测试分组和人工复查的价值，不模拟厂商模型。
- **本地保存。** 用 RawTherapee 时，给同一组加载部分参数选 Preserve，避免 Fill 将未选项重置为默认值。A、B、C 分目录输出，勾选 Save processing parameters with image，留存每张输出对应的 `.out.pp3`。参数文件只反映该版设置，调整顺序单记。[RawPedia 参数与旁车](https://rawpedia.pixls.us/sidecar_files_-_processing_profiles/)
- **判定。** 隐去版本名，先按时间看整组，再以 100% 看同一位置。逐组记色温跳变、面部或衣料新增剪切、细节变糊的张数，以及人工复核分钟。出现一项损伤即退回上一版，未见改善选 A。不得以某种肤色数值作为统一目标。
- **日志示例，虚构。** `F03-04 | 直闪 | 参照 F03-01 | B→C | 曝光 +0.2→+0.1 EV | 白平衡未变 | 额头泛白 | 待复核 | 可退 B`。实际记录再加源文件标识、软件版本、参数文件路径、复核人和输出文件名。
