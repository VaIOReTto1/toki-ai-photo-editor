# 看清选中的是哪一项，再看画面哪里变了

[完整图源、哈希和取样位置](sources.json) · [方法与复测命令](method.md) · [画质修复读数](quality.json) · [越南教程读数](readings.json)

本次有两张新底图。英文版的画质修复能核实从 Original 切到 AI UHD，越南旧版能看到滤镜页、编辑页与自动人像页的同图预览。两例滑杆均没有屏显数字。基础曝光、负向氛围、色散及蓝紫青 HSL 仍缺可归因的新增对照。

## 画质修复后，衣料纹路变强，能说原来的细节找回来了吗

[美图英文官方，2026 年 1 月 13 日](https://www.meituxiuxiu.com/academy/best-image-enhancer-tools)第一节给出同一位男士的手机界面。[图 3](https://xiuxiu-wp-release-static.meitudata.com/wp-content/uploads/2026/01/20260114153025484-496x1024.jpg)在 Quality Restoration 下用红框选中 Original。[图 4](https://xiuxiu-wp-release-static.meitudata.com/wp-content/uploads/2026/01/20260114153033333-495x1024.jpg)红框移到 AI UHD，Intensity 滑块在最右端。两页 AI UHD 旁都有粉色标记，不能靠那个标记判断选中项。没有锐化或清晰度单项的读数。应用版本、之前的处理与截图间操作未知。

下表在两张公开 JPEG 上比较。Y′ 是 0 到 255 的编码亮度。D₁、D₄ 是相距 1、4 像素的亮度绝对差均值，横纵各占一半。**若只把整框亮度加上常数，或在不截断的情况下乘同一正数，D₁/D₄ 不会变。** 比值上升说明短距离的起伏相对更强。它不衡量纹理真伪。

| 区域 | 起始 Y′ | 起始 D₄ | D₁ 前 → 后 | D₁/D₄ 前 → 后 | 移框与错位后的比值变化范围 |
|---|---:|---:|---:|---:|---:|
| 画面右侧外套 | 21.08 | 2.26 | 0.68 → 2.68 | 0.300 → 0.642 | +0.341 至 +0.350 |
| 右侧暗背景 | 20.09 | 2.23 | 0.56 → 0.54 | 0.250 → 0.246 | −0.009 至 +0.004 |
| 卷发 | 19.63 | 5.10 | 1.49 → 4.58 | 0.292 → 0.530 | +0.231 至 +0.243 |
| 格纹围巾 | 73.37 | 20.97 | 6.23 → 13.19 | 0.297 → 0.394 | +0.082 至 +0.100 |
| 蓝衬衫 | 71.81 | 13.76 | 4.12 → 6.86 | 0.299 → 0.343 | +0.037 至 +0.051 |
| 左侧浅背景 | 235.30 | 4.92 | 1.28 → 2.05 | 0.259 → 0.329 | +0.060 至 +0.081 |

**三处容易看错。**

1. 深色外套和暗背景本来几乎一样亮，四像素差也接近。拆开方向才看见，外套起始横向和纵向差分别为 2.39、2.13，背景却是 4.04、0.42。两框起始纹理不同，无法据此判断应用识别出外套或背景。
2. 围巾的一像素差增加约 6.96，超过右侧外套的 2.00。按短距相对长距的增幅看，右侧外套更显著。只看绝对差容易被原有的大格纹影响。
3. 左边浅背景的短距起伏也增强了，右侧暗背景则没有稳健的同向结果。换用网页直接展示的另一套 WebP，按 2、6 像素取差。右侧外套比值从 0.391 到 0.755，暗背景从 0.334 到 0.332。两种尺寸来自同一对截图，不能当成两次独立实测。

**操作建议。** 如果打开 AI UHD 是为了看清围巾，先对照格纹的走向和交叉处，再看暗外套有没有多出规律细纹、背景是否跟着变粗。若变化过头，先往回收 Intensity，退到 Original 核对。原图质量未知，缺少独立高清底片，无法从更强的细纹认定还原了实物。这里只看到了最右端的一次预览，没有实测回退过程。

## 自动人像之后，左右草坡都亮了，通道差却一减一增

[越南 QuanTriMang，2018 年 8 月 4 日](https://quantrimang.com/cach-su-dung-meitu-tren-dien-thoai-156170)第二节第 2 步用了同一张草地人像。下列编号按正文图片文件名。版本和系统未核实，不能假设四张截图之间只操作了一项。

- [图 7](https://st.quantrimang.com/photos/image/2018/08/04/cach-su-dung-meitu-7.jpg)为编辑页，红箭头指向 Làm đẹp。[图 8](https://st.quantrimang.com/photos/image/2018/08/04/cach-su-dung-meitu-8.jpg)为 Bộ lọc 滤镜页，Freshen Up 分类为红色。Sửa lại 滑块靠左，Bộ lọc 滑块靠右，具体滤镜名称不清。7→8 只计为混合变化。
- [图 9](https://st.quantrimang.com/photos/image/2018/08/04/cach-su-dung-meitu-9.jpg)回到编辑页，8→9 用于估计切页时画面差异。[图 10](https://st.quantrimang.com/photos/image/2018/08/04/cach-su-dung-meitu-10.jpg)底部写 Tự động，选中 Portrait，滑块靠右。9→10 只代表进入这一自动处理预览前后的变化。前一滤镜是否完整保留无法逐项核实。

每格依次为 ΔY′、ΔC。C 是逐像素 RGB 最大与最小通道的差，再对区域取均值。它不能替代饱和度滑杆。

| 区域 | 7→8 滤镜页 | 8→9 返回编辑页 | 9→10 自动人像页 |
|---|---:|---:|---:|
| 左草坡 | +26.73，+3.97 | +0.04，+0.13 | +18.78，−7.38 |
| 右草坡 | +20.41，+37.95 | −0.17，+0.14 | +17.57，+4.81 |
| 深色头发 | −3.22，+8.22 | +0.33，+0.21 | +2.36，+1.58 |
| 浅色衣肩 | −3.13，+24.03 | −0.71，+0.17 | +7.89，−12.46 |

**为什么两处草坡的蓝相对红都增强，C 却反向？** 图 9 和 10 中，两块草坡的所有采样点都是 G 最高或并列最高。此时每个点恰好满足 C = G − (R+B)/2 + |B−R|/2。分开这两项，可以核对各自的贡献。

| 9→10 | B−R 均值前 → 后 | G 相对红蓝平均值的增量 | 红蓝绝对差一半的增量 | 合计 ΔC |
|---|---:|---:|---:|---:|
| 左草坡 | −9.70 → −5.86 | −5.695 | −1.685 | −7.380 |
| 右草坡 | +28.00 → +36.15 | +0.733 | +4.075 | +4.808 |

左坡的蓝原本低于红，后来红蓝更接近，绿色相对优势也缩小。右坡的蓝原本高于红，后来差距更大。共同移框和仅移后框时，左坡 ΔC 在 −7.90 至 −6.60，右坡在 +4.07 至 +5.65。两处都变亮，B−R 也都增加。这里解释的是三通道怎样合成读数，不能反推应用内部用了哪种算法。

衣肩在最后一步亮了约 7.89，C 却下降约 12.46。头发首尾亮度只差 −0.54，移框后正负都可能，期间经历了先暗后亮。若只想让人物更亮，先在自动处理页和进入前之间切换，看衣服、头发与两边草坡，再决定是否减弱自动效果。给全图加饱和度可能继续拉大右坡的通道差。正文提到人像虚化，但两坡 9→10 的 D₁/D₄ 变化在错位检查中都跨零，无法确认背景一致变糊。

## 遇到相同的名字，先找所在页面

- [英文滤镜教程](https://www.meituxiuxiu.com/academy/mastering-photo-filters-with-meitu-a-beginners-guide)的[图 3](https://xiuxiu-wp-release-static.meitudata.com/wp-content/uploads/2025/07/20250718092721399.webp)里，Brightness 是 Featured 的滤镜缩略图。[图 4](https://xiuxiu-wp-release-static.meitudata.com/wp-content/uploads/2025/07/20250718092729920.webp)选中的 Delicacy 也属于 Filters。它们不能当作基础亮度或曝光。
- [英文画质教程](https://www.meituxiuxiu.com/academy/how-to-use-meitu-image-enhancement-tools-for-stunning-results)里的 Portrait 位于 Quality Restoration。[图 2](https://xiuxiu-wp-release-static.meitudata.com/wp-content/uploads/2025/07/20250718092559438.webp)白衣人物、[图 3](https://xiuxiu-wp-release-static.meitudata.com/wp-content/uploads/2025/07/20250718092607634.webp)红衣人物、[图 4](https://xiuxiu-wp-release-static.meitudata.com/wp-content/uploads/2025/07/20250718092614277.webp)花裙人物换了底图。不能和越南教程的自动人像连成强度曲线。
- Pippit 的[印尼文](https://www.pippit.ai/id-id/resource/meitu-photo-and-video-editor)、[葡文](https://www.pippit.ai/pt-br/resource/meitu-photo-and-video-editor)及[英文](https://www.pippit.ai/resource/meitu-photo-and-video-editor)共用[同一张桌面端截图](https://p16-seeyou-sg.ibyteimg.com/tos-alisg-i-2zwwjm3azk-sg/2bd61a750ec346ad9733c0b3831944a3~tplv-2zwwjm3azk-compress:q75.image)。左侧选中 Portrait，列出 Smooth、Whitening 等入口。38% 位于 Compare 和 Layer 之间，不能记作手机 HSL、曝光或人像强度。三种语言只算一个排除例。
