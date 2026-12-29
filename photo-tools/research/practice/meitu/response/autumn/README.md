# 秋树的高光和暗部，为什么不能照教程文字归因

[这篇手机美图秀秀经验](https://jingyan.baidu.com/article/148a1921f643fd4d71c3b187.html)发表于 2018 年 1 月 25 日。界面用“增强”“高光调节”“暗部改善”等旧名称，没有原生数字标签。选择项、滑块位置可查，文字中的精确值未经界面核实。第 4 步的文字给了接近右端的饱和度，但图中滑块在整条约八成位置，离右端仍有明显余量。这里一律按相邻截图比较，承认前一步可能还有未显示的变化。

| 相邻步骤与图 | 前一步 | 后一步 | 画面实见 | 应该同时看什么 |
|---|---|---|---|---|
| [3](https://bj.bcebos.com/exp-picture/84010e2a04e23ea2c2cdfbc92b10bc33ed38c326.jpg) → [4](https://bj.bcebos.com/exp-picture/a31e1214c27bd2828519faf53cb1eef97ebd3627.jpg) | 亮度在中点偏右 | 饱和度明显右移 | 蓝天与棕叶颜色同时增强。蓝天与落叶的通道极差分别增 33、41，Y′ 分别变 −3.0、+2.2 | 蓝天与棕叶的明暗方向不同，不要用一个亮度数字代表整张图 |
| [4](https://bj.bcebos.com/exp-picture/a31e1214c27bd2828519faf53cb1eef97ebd3627.jpg) → [5](https://bj.bcebos.com/exp-picture/c8373cbc7dc5cf6738cf8ef58e96b814f5d02627.jpg) | 饱和度右移 | 对比度偏右 | 天空 Y′ 增 5.7，底部石块减 2.1 | 先看亮天空和暗石头是否同时失去细节 |
| [5](https://bj.bcebos.com/exp-picture/c8373cbc7dc5cf6738cf8ef58e96b814f5d02627.jpg) → [6](https://bj.bcebos.com/exp-picture/c99358fe474ec2832e2f605cbe4f50b8b53e1c27.jpg) | 对比度偏右 | 色温略偏左 | 天空红减蓝变化 −27，落叶却为 +23 | 这种异向变化可能还夹有别的步骤，不能把它单独归给色温 |
| [6](https://bj.bcebos.com/exp-picture/c99358fe474ec2832e2f605cbe4f50b8b53e1c27.jpg) → [7](https://bj.bcebos.com/exp-picture/a99a494afa32939c0a6784015719ce2c5a1b1527.jpg) | 色温略偏左 | 高光在中点左侧较远 | 天空、枝条、落叶、石块的 Y′ 分别变 −6.6、−6.8、−7.6、−6.1 | 暗物也受影响，不能把这组校准成只改亮部 |
| [7](https://bj.bcebos.com/exp-picture/a99a494afa32939c0a6784015719ce2c5a1b1527.jpg) → [8](https://bj.bcebos.com/exp-picture/a1780d1fceecd3d958e5a9776799594305010827.jpg) | 高光在中点左侧较远 | 暗部在中点稍左 | 选中项、箭头和滑块位置变了，照片取样框里 586,080 个像素的 RGB 却逐点完全相同 | 无法确认哪一步已渲染。不要把前一步的变暗算在暗部名下，也不能说暗部无效 |

数值为同坐标后减前的中位数。Y′ 按 8 位编码 RGB 的 0.2126、0.7152、0.0722 加权。通道极差为最大通道减最小通道。两者均不代表应用的滑杆单位。原始截图 900 × 1600，取样框左上为 (10,268)，宽 880 高 666。比较未缩放、未移位的图像。每对按横纵步长 4、边缘留 7 像素共取 35,371 点，分区步长 2。另比较同一框的每个 RGB 值，6 → 7 有 584,653 点变化，7 → 8 为零。

[分区与来源文件](autumn-data.json) · [分区结果](autumn-stats.json) · [全框结果](autumn-full.json) · [两种复核](check-autumn.cjs)


在本目录用 `node check-autumn.cjs 素材目录` 核查已有的六张公开配图，文件名见来源表。仅第 4 张沿用复核时的 `autumn4check.jpg`，图序按正文步骤。明暗和 RGB 原值保留各自的读法。
