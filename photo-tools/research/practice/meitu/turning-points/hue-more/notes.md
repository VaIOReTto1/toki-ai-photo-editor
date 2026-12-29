# 看到蓝色勾选，先找固定蓝色圈

韩文公开教程里同一张蓝底照片可见三个蓝色圆点。**当前打勾的是吸管取样位置，固定蓝色仍在右侧。** 不能把圈出来的蓝色记为蓝色 HSL 操作，更不能据此补出青色按钮或推定紫色响应。

## 蓝底、格纹领结与三张连续截图

[韩国 DCInside 教程第 6 节](https://gall.dcinside.com/mini/board/view/?id=ryosanzirai2&no=328657)文字明确让读者选择 스포이드（吸管）。下表图序取作者的小节编号。图源、尺寸和摘要见 [ui.json](ui.json)。截图版本与保存状态未知。

| 原文步骤 | 实际能看见的内容 | 可确认的范围 |
| --- | --- | --- |
| 6-1 | 红圈标出 토닝，旁边另有 편집 与 리터치 | 调色入口，未见滑杆 |
| 6-2 | 底部 색상 分类下划线呈红。作者圈住 HSL，但红显的是 채도，滑杆在中点，读数 0。全局栏还有 온도 和 톤 | 这里的 0 属于全局饱和度 |
| 6-3 | 左上有吸管，红圈中的第一颗蓝色样点打勾。右侧可辨红、橙、黄、绿、蓝和部分紫色，绿蓝相邻。톤、채도、밝기 各显示 0 | 三根滑杆分别对应所选颜色的色相、饱和度、明度。没有非零终点 |

复核时看 6-3 圆点行，从左到右区分 x 约 60、138 的两个蓝样点和 x 约 762 的固定蓝。图宽 850。即使看见这三个点和蓝色背景，也不能推定这三者有相同的颜色选择范围。6-2 和 6-3 都出现 톤 字样，先辨全局工具条与三杆面板。后文出现 EPIK，不能接作美图终点。

## 其他容易误读的图文

- [美图设计室 HSL 教程](https://www.designkit.cn/article/hsltiaose)介绍滑杆概念。[正文配图](https://xiuxiu-pro.meitudata.com/poster/3c8a64d0e9cb6d275c37fa0d8f03bb95.png)为彩光笔记本电脑，未展示手机界面或固定色圈。
- [日本 Filmora 服装换色整理](https://filmora.wondershare.jp/ai/apps-change-the-color-of-clothes.html)在 Meitu 一节推荐 AI Agent 的文字换色。HSL 调节色相、彩度、輝度的文字出现在 Filmora 教程，不能移到 Meitu。
- [美图秀秀怎么把天空 P 蓝](https://jingyan.baidu.com/article/7908e85c4ee775ee491ad202.html)写的是抠图、换背景。[对图片色彩进行调整](https://jingyan.baidu.com/article/020278116a788c5acd9ce51f.html)虽提到 HSL 和色调分离，作者用 Windows 7 和美图秀秀 6.5.2.5。
- [修复夜晚弱光照](https://pcedu.pconline.com.cn/1288/12880210.html)的“弱光”是拍摄条件。正文依次用影楼特效、皮肤美白和磨皮，没有光线校正中的弱光单开。
- [夜空亮度教程](https://jingyan.baidu.com/article/c35dbcb01526f8c917fcbc14.html)有同景的云和远处灯光。[图 4](https://bj.bcebos.com/exp-picture/3fc72e486143d7d41b95755f7da75f0f832b5038.jpg)只见亮度按钮被标出，[图 5](https://bj.bcebos.com/exp-picture/1d735518512c8cf185035787c384cde34a2c4638.jpg)与[图 6](https://bj.bcebos.com/exp-picture/7a3e980e7c75e5f49b519fb9b1ceaad7736bbc38.jpg)有朝右和朝左的滑杆，缺选中控件名称和读数。按本文口径没有同图同控件的带值终点。

## 复核边界

这轮从美图官网 [网站地图](https://www.meituxiuxiu.com/sitemap.xml)、公开搜索结果与百度经验的相关文章查找线索，排除已列入 response、light-scenes、turning-points 的来源。只核对公开文字和静图，不依赖视频、私人照片或登录内容。按源页图序核对入口、选中色圈、当前红显控件、数值、照片是否一致和其他步骤。图序是定位依据，不代表中间操作全部可见。未获得可单独归因的新蓝色饱和度负向、蓝色色相正向、紫色或青色各方向、弱光或色散样本。本轮未对不合格画面做效果测量。

## 另有一组逆光与闪光灯的相邻界面

[球衣店人像](shop.md)上，左、右两件白衫在逆光页相对入口都更亮。普通闪光灯从 100 调到 56 的两张截图中，左侧白衫变暗，右侧却变亮。逆光起值未展示，闪光灯页也无法读回逆光设定。不要把两段连成一次叠加操作。

[界面配图的核对程序](verify_ui.py) 默认只查清单。运行 `python3 -B verify_ui.py --fetch` 时，仅用 curl 在内存中核对 3 张韩文截图和美图设计室插图的 PNG 尺寸、字节数和 SHA-256。也可用 `--folder 本地目录`，文件名为 6-1.png、6-2.png、6-3.png、official.png。图源如发生变动应停止使用旧判断。按键与勾选的判断来自目视，摘要只能核验文件版本。
