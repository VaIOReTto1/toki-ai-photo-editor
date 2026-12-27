# Adobe、Lightroom 和手机里相似的调节项

[回到研究设计](protocol.md) · [查看实测](chart.md) · [Lightroom 档案](archive.md)

**最能直接沿用的是画面目标。** 例如背光的人脸还在阴影里，能读到眼神，身后的亮墙保持明亮。先把这三处关系说清楚，再决定怎么调。

## 先分清使用的是哪种工具

- [Adobe 对 Camera Raw 与 Lightroom 的说明](https://helpx.adobe.com/be_en/camera-raw/desktop/get-started/overview-and-setup/introduction-camera-raw.html)确认这两者共享图像处理技术。同一个 RAW 文件、相互兼容的版本与处理版本、相同配置和初始设置下，可以通过 XMP 交换支持的显影设置。应复查蒙版支持、相机配置、白平衡、HDR/SDR 显示和导出空间。有些物体选择需要重新计算。
- Photoshop 经过 Camera Raw 显影后的像素图层，再调一次图层亮度、曝光或曲线，起点已有改变。本实验用的 Adobe 连接器提供单独的图像调整接口，仅凭调节项名字无法推断使用了哪个版本的 Lightroom 或 Camera Raw。本次没有运行 Lightroom 桌面端、移动端或美图实机。
- [Adobe 对曝光和色调的说明](https://helpx.adobe.com/lightroom-classic/desktop/process-and-develop-photos/image-tone-color.html)把 +1.00 曝光解释为类似增加一档入光。屏幕显示有编码、色调曲线和高光处理，不承诺所有像素的数值翻倍。不同的[处理版本](https://helpx.adobe.com/il_en/lightroom-classic/desktop/process-and-develop-photos/develop-module-options.html)可能改变滑杆与外观。优先保存处理版本信息。
- 本次直接照写的对照只在[本地研究近似](../../../../phone/meitu-preview.cjs)中执行。美图能识别文字，说明工具接受这些字段。数值是否达到预期仍需在同一张照片、同版 App、同一导出设置下用实机对照。[原项目的实机核验入口](../../../../phone/meitu-device.cjs)只用合成图，不需要私人照片。

[Lightroom 的 Apply Edits 文档](https://developer.adobe.com/firefly-services/docs/lightroom/guides/apply-edits/)说明该接口对应 Lightroom 编辑面板，列出的曝光范围是 −5.00 至 +5.00，对比度为 −100 至 +100。此次连接器的曝光输入范围是 −20 至 +20，对比度 −50 至 +100。色温用 Lab 的三个分量。即使区间相同，也不保证内部曲线或图像起点一致。温度、色调尤其不能靠改字段名对接。局部选区、曲线和未被用户验证过的美图颜色名都不要写进读取文本中。

[高光试验](whites.md)里，两个调整一次提交，和先调曝光导出再压高光，解码 RGB 相同。倒过来则有差别。几个结果只能说明此连接器、这两个剂量和这张色卡。Lightroom 与 Camera Raw 中在同一原文件上来回拉滑杆，没有中途导出量化，不能照此推断。

## 看画面再选控件

| 想改变的地方 | Lightroom / Camera Raw | 美图中可以试的项 | 用什么检查效果 | 何时收回 |
| --- | --- | --- | --- | --- |
| 整幅光量或中间受光面 | Exposure | 曝光或亮度，先择一 | 同时看有颜色的中间色、白衣和发丝边缘 | 白衣先连成一片或黑衣变灰，减小或改用更窄的作用范围 |
| 亮面里的形状 | Highlights，必要时 Whites | 高光 | 亮字对白底、鼻梁对面颊、雪坡对脚印 | 亮部变脏、光泽与天空一起灰，退回一部分。已全白的位置不声称恢复细节 |
| 阴影内容和最深处 | Shadows，另查 Blacks | 暗部为主，深色边界单看 | 眼神与发根、门洞与暗墙、夜路与屋檐 | 暗处仍有轮廓时别再抬，若只有人脸需要亮，整片街道已发灰就停 |
| 让亮面与暗面分开 | Contrast 或点曲线 | 对比度，必要时配合亮度 | 亮、暗、中间三处都检查 | 头发和衣领粘住、皮肤过硬或浅色织物失去过渡 |
| 校正混光 | Temperature 与 Tint | 色温、色调 | 同一光源下的中性色与肤色，再看暖灯是否还暖 | 不能把暖光下的围巾当标准灰，RAW 的绝对色温不直接填成相对格数 |
| 颜色厚度 | Saturation 与 Vibrance | 饱和度，按需单色调整 | 只观察色相接近的材料能否分开，亮度确定后重看嘴唇与脸颊 | 肤色和环境主色同时失真，先撤整幅饱和度 |
| 局部颜色干扰 | Color Mixer 中 Hue、Saturation、Luminance | HSL 色相、饱和度、明度 | 红招牌、嘴唇与脸上的反射可能共享色域 | 同色物体受牵连时减量，无解时承认全局局限 |
| 局部曝光和纹理 | 蒙版、局部曝光、Texture 等 | 不自动转换 | 相近亮度和同色的区域若要向两边走，检查全局调整是否能分开 | 仍需分区时先留出干净底稿，保留纹理，不用锐化、补光替代蒙版 |

亮度、曝光、光感、暗部与补光可能重叠。复盘时固定取景和观看大小，在完整方案上每次暂时撤一项或一组，观察哪个动作真的改善了目标、哪个引入副作用。实际发给用户的美图文字仍从原片出发一次导入，不分批叠加，裁剪单独说明。
