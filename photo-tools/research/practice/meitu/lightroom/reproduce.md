# 复核方法

先读[题目与约定](protocol.md)、[制稿前的校验清单](lock.txt)、[同源替补规则](sample-change.md)和[复看条件](review-rules.md)。这轮从代码版本 `7d10407` 继续。题目和提示在 `84df35d` 登记。新增同源剔除规则 `56458e4`，已用替补分别记录在 `07c81c9`、`c12671d` 和 `4ea1c95`。未变更主比较或样本量。

制稿封存于 `b5dc6fe`，复选封存于 `880fe74`，盲评结果和重放记录在 `b18eda0`。此后才打开另存的参考，首份比照封存于 `2740e25`。后续复看不改动上述输入、稿件与计票。

## 不需要图库的核验

从本目录运行，Node 与依赖沿用仓库，Python 只需标准库。安装与完整检查见[项目根目录](../../../../../README.md)。默认不连接应用，也不访问个人相册。

```sh
python3 frame.py
python3 archive.py
python3 paths.py
node chart.cjs
node chart-fit.cjs
node bounds.cjs
node red.cjs
node stack.cjs
node whites.cjs
node audit.cjs
node replay.cjs confirm
node distance.cjs
python3 results.py
python3 strength.py
python3 transitions.py
python3 consistency.py
python3 orientation.py
python3 overlap.py
python3 post.py
python3 direction.py
python3 hsl.py
python3 preference.py
node close.cjs
python3 close_notes.py
node migration.cjs
python3 writeup.py
node reader-pack.cjs
node --test transfer.test.cjs reader-layout.test.cjs close.test.cjs migration.test.cjs
python3 -Werror -m unittest test_evidence
```

- `frame.py` 核对原始题单、各组配额、排重、两份提示及替补登记。有效题位以 `frame.verify()` 和 `stock.cjs` 导出为准。原题单 `inputs.tsv` 保留历史快照，不得直接作图像清单。替补校验记录保留两组未制稿原页的摘要。
- `archive.py` 从历史汇总重建说明，`chart.cjs` 核实色卡、回读的分块上下界和对齐记录，`chart-fit.cjs` 从存档读数重算三种力度和所有测试色块。`bounds.cjs` 额外重算单项的 201 个整数在所有色块上的最大误差下界。`red.cjs` 另外检查同一档红色饱和度对两侧相邻颜色的影响。`stack.cjs` 单独用已保存的实测结果复核六项合用的情况。只有持有原 PNG 的本地研究端能重新读图。
- `audit.cjs` 关联每次操作、上一步像素摘要、调节组、对应展示、每张盲票与成对比较。`results.py` 按版面上的位置与展示摘要独立还原各票，重新确定选择和计数。改变一个局部结论不能靠单独重写汇总表通过。每条主对照只用一次，重复图对按同票复用。
- `replay.cjs confirm` 检查[本地重放清单](receipt.json)与原始记录相符。没有图库时不会重建图像。清单用于检查数据相互一致，无法验证一次主观选择一定正确，也不能替代独立的人类评价。
- `close.cjs` 检查全部[逐图学习笔记](close.md)中指明的操作在制稿时已经存在，完整稿、撤回稿和有效参考的像素标识应与两次显示记录相符。带缓存路径运行时重新生成和对比 150 页的逐格显示摘要。保留原片时检查未获选的第一稿。
- `migration.cjs` 单独校验[六栏笔记](migration.md)的范围、顺序、各张照片展示用的像素标识及文档。带缓存路径时复算所有 33 页的 594 格并比对显示摘要，原生与展示两级分开检查。这一轮是已知参考和误差的观察。
- `strength.py`、`post.py` 和 `writeup.py` 根据各阶段证据重算三种力度、参考读数、两处反向的区域和逐图说明。独立复看时写下的文字保留原样。[复盘题名](topics.json)在读图后补写，与抽样小类分开。`writeup.py` 生成按题名查阅的索引，验收不使用题名。`reader-pack.cjs` 核对读本、每一份可导入的参数与源码顺序。`TOKI_MEITU_LAYOUT=1` 时额外启用断网 Chromium 窗口排版测试。

## 有合法本地研究缓存时

目录结构沿用之前的[美图复核记录](../reproduce.md)。`ROOT` 指个人研究缓存根目录，`OUT` 为空白的外部临时目录。采样另外需要 NumPy 与 Pillow。色卡目录只包含用项目生成的标准图及此前已保存的无损回读，不需要或接受任何手机私人图片。避免把缓存与原图放入版本库。

```sh
mkdir -p "$OUT"
OPENBLAS_NUM_THREADS=1 python3 sample_new.py "$ROOT" "$OUT" --reserve 6
cmp inputs.tsv "$OUT/inputs.tsv"
python3 library.py "$ROOT" > "$OUT/library.json"
cmp library.json "$OUT/library.json"
python3 histories.py "$ROOT" > "$OUT/paths.json"
cmp paths.json "$OUT/paths.json"
node chart.cjs "$CHARTS"
node whites.cjs "$CHARTS"
node replay.cjs all "$ROOT" > "$OUT/replayed.json"
node replay.cjs confirm "$OUT/replayed.json"
node distance.cjs "$ROOT"
node references.cjs "$ROOT"
node close.cjs "$ROOT"
node migration.cjs "$ROOT"
```

抽样程序只计算原始研究输入的抽样信息，不做任何显影。后补名单 `ordered.json` 需按顺序与[实际替换记录](amendments.json)比对。所有展示与图像重放都使用替补后的清单。`library.py` 打开只读 Lightroom 目录，避开本次所有 FiveK 题号。`histories.py` 另查每位摄影师选中的历史位置和操作顺序，只输出分组统计。现场使用的目录与表不随代码发布，不能用任意新版导出无损替代。核对原始色卡时用的文件名为 `chart.png` 与 [11 个首测请求](chart-requests.json)、[8 个追加请求](whites-requests.json)的键名加 .png。原文件和 RGB 摘要分别记录。

分组重放可用 `node replay.cjs authors "$ROOT" 1 5` 等分段，每段都重做各自的调节和撤回。复选和验收页另用 `node replay.cjs selection "$ROOT"`、`node replay.cjs judges "$ROOT"`。把所有独立结果文件一起交给 `node replay.cjs confirm`，会与一次完整执行检查同样的摘要。缺任一小组的逐步重放都会报错。参考测量仅在上述封存全部存在时运行。

稿件的摄影判断、匿名票和手动复看的说明均为本次会话记录，重放不会生成新的票，复核数据也不会用来替这些照片改选。两组实际调节日志以光线、补光、总体颜色、HSL、分离色调和最后细节的顺序记录，专用术语见[原字段说明](../records.md)。这是为了拆开观察作用，不意味着实机需要分次导入。
