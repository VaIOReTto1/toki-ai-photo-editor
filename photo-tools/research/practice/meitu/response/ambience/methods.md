# PhotoFleem 手机操作图的复测方法

只读 2024 年三篇公开教程里 9 张带界面的插图。未调取作者相册、私人图、末尾成片或任何登录内容。JPEG 仅在内存解码，没有保存、输出或编辑图像。这里的单位是网站展示预览的码值。没有直接运行该版本应用或验证实际导出文件，不能据此反推官方算法或移植精确增益。

## 位置与读数

界面以原 JPEG 左上角为原点，先 x 后 y。记录中的 a、b 为首张操作图左、右，c、d 为次张操作图左、右，e 为末张操作图选定面板。3e 用末图左侧，右边菜单盖住预览，已舍弃。数字与按钮中心坐标见 `ui-readings.json`，原始插图 URL、分辨率与文件字节 SHA-256 见 `sources.json`。面板位置见 `measure_thai.py` 的 PANELS。位置近似值用于复核，用文字标出的数值优先，绝不以轨道估算替代数字。滤镜没有可读数字，滑块中心相对可见轨道起止位置约为 6b 50%、3b 41%、4e 69%。控件可运动的端点未标明，以上是几何位置，不能当作精确数值。

- 自然篇 6a–e 使用 [6a/b](https://photofleem.com/wp-content/uploads/2024/06/Meitu-korea-girl-12-1024x1024.jpg)、[6c/d](https://photofleem.com/wp-content/uploads/2024/06/Meitu-korea-girl-13-1-1024x1024.jpg)、[6e](https://photofleem.com/wp-content/uploads/2024/06/Meitu-korea-girl-14-552x1024.jpg)。光线页 6d 在亮度、对比度、曝光之后另有感光相关按钮。6e 选择的是阴影和褪色之间、方框内星光图标的 บรรยากาศ。本文按语义和位置译为氛围。泰语区域版、中文同名按钮和目前版本之间未做等价测试。
- 肤色篇 3a–e 使用 [3a/b](https://photofleem.com/wp-content/uploads/2024/06/meitu-chinese-girl-02-1024x970.jpg)、[3c/d](https://photofleem.com/wp-content/uploads/2024/06/meitu-chinese-girl-03-1024x970.jpg)、[3e](https://photofleem.com/wp-content/uploads/2024/06/meitu-chinese-girl-04-1024x970.jpg)。3d 选中太阳图标的亮度，右侧依次可见对比度、加减标记的曝光。3e 进入颜色页选择温度计，HSL 仅露出入口。该页的其他颜色工具不能凭图标等同于色散。
- 逆光篇 4a–e 使用 [4a/b](https://photofleem.com/wp-content/uploads/2024/06/meitu-backlit-bright-girl-02-1024x970.jpg)、[4c/d](https://photofleem.com/wp-content/uploads/2024/06/meitu-backlit-bright-girl-03-1024x970.jpg)、[4e](https://photofleem.com/wp-content/uploads/2024/06/meitu-backlit-bright-girl-05-513x1024.jpg)。4b 上方冷暖轨道已偏向冷侧，低于中点。下方显示的 50 仅是肤色处理强度。作者还提到调低强度，调低前的值没有展示。4c/d 从人像处理返回编辑，4d 底部有模板浮层。

## 几何核验和读数范围

1. 在预览内容内按 x=3.5%–96.5%、y=11.4%–87.0% 的共同矩形采样，端点取整、右下不含。排除顶部比较图标、底部浮层和注释箭头，结论只适用于这块区域。
2. 用前图预览局部坐标换算到后图局部坐标。公式为 `x₂ = tx + sx × x₁`，`y₂ = ty + sy × y₁`。fit 字段依次为 tx、ty、sx、sy，位移单位是后图像素。要回到整张 JPEG 坐标，还须减掉前图面板原点并加回后图面板原点。
3. 用局部归一化的两层高斯差分做纹理配准。每隔 4 像素取网格，交替点用于拟合和核验，ncc 是核验点的相关系数。再把核验点放入 4×5 块，固定全局比例，拟合各块的剩余平移，保留每块 dx、dy 与相关度。未按照局部位移扭曲画面。P90 表示这些块的位移长度第 90 百分位。测量时另将落点向上、下、左、右各扰动 0.5 像素，在隔点子网格计算均值最大偏移，见 stress_halfpx。此量只检验错位敏感度。
4. 主统计量先在内存用对应尺度的低通核取局部均值，前图标准差 1.35 像素，后图按拟合比例换算，用双线性查值，减少两张 JPEG 重采样对颜色统计的偏差。raw_delta 另列无低通的通道均差。start 和 delta 向量依次为 R、G、B、Y′、RGB 通道极差、C*、a*、b*。Y′ 用 0.2126R + 0.7152G + 0.0722B 表示，极差为各点最高通道减最低通道再求平均，前五项用 0–255。C* 按近似 sRGB、D65 算 CIELAB 彩度，源图未带 ICC，此项只供交叉核对。上述量不等同于应用滑杆值、辐照量、EV 或 HSL 的 S。
5. tone 按前图 Y′ 分 [0,55)、[55,110)、[110,165)、[165,220)、[220,256) 五档，color 按前图 C* 分档，键是左端点。roi 为人工框选的可见区域，REGIONS 给出各篇 a 面板预览内坐标，再按宽高转到各前图。局部框包含受光和阴影，会有邻近颜色混入，不能证明应用内部使用了人像遮罩。y_p90p10 是同一区域 Y′ 的第 90 百分位减第 10 百分位。统计点高度相关，三张不同场景、同一教程中的多组差分不能算成大量独立实验。

## 离线复核与重新取数

- 当前文件夹运行 `python measure_thai.py` 默认离线，仅验收已有数字和输出所有组，不读取原图。原始 SHA 只能在拿到对应图时校验。
- 如有原始公开配图，按 URL 的原文件名放在独立文件夹，执行 `python measure_thai.py --folder 文件夹`。如明确需要在线重测，可执行 `python measure_thai.py --public`，只读取来源表中的 HTTPS JPEG，不保存图。两个模式均逐图校验文件摘要和尺寸，复算变换与测量结果，并比对已存值。可选 `--out 新文件名.json` 保存复算数值。
- 依赖 Python 3、NumPy、SciPy、Pillow。在线模式另用 curl。站点若替换图像或重新压缩，哈希将不符，脚本会停止，不能混作同一次观测。验收阈值用于发现明显异常，不能当作物理误差上限或显著性检验。
