# 怎样复核独立追测

[事前方案](protocol.md) · [制稿输入](inputs.tsv) · [排除旧图](../sampling/README.md) · [两轮计分](study.py) · [参数和像素定义](../blind/method.md)

## 一张图走过哪些步骤

每组 18 张，B 和 V 各有一份独立过程。同一组的两套说明分别由新会话阅读，并各自打乱题序。每页 6 题，最多两份手写全局和一次局部，不生成交叉选项。没有强制去掉局部或叠加局部。样本是原生研究缩图，画面保留缓存方向。部分图横置，未凭内容猜方向或更改构图。

1. 看原片 O 写意图、保护对象、三个区域和全局指令。看 G 页后先选稿，写一条可见的理由，提交后才看到各稿整体亮度的第 5、50、95 百分位和新增通道端点。两组都不会得到首批 U 额外看到的三处详细光色表。
2. 自行选择是否换底稿和单独试局部。试过时会再看同一底稿、局部及实际变化图，核对影响的位置。最后将原片与各稿重新排列。同一像素只占一格，再看图作最终决定。
3. [每组记录](entries/01.jsonl)按制稿顺序保留初选、换序、试过的参数、保留和撤回理由。initial 的字母对应当时的全局页。final.pick 是重排页上的位置，final.from 才是实际入选的方案标号。留用 L 时读 trial.base 找底稿。保留原片时恒等曲线只为核对。锁定时每一页分四次提交，[回执](entries/receipts.json)共 240 次。
4. [评审页记录](entries/panels.json)里每题按原片、左、右登记 RGB 摘要。原票表的 left 列给左边的实际稿别，choice 列字母 A 表示选左、B 表示选右。特别注意位置 B 未必对应现行流程 B。某份稿与原片像素相同时，选中它也按原片计。两份候选彼此像素相同时整题单列。第三轮不改前两轮的结论。

## 能独立核实到哪里

方案在 `d877018`，主统计及边界测试在 `d5fdeaf`。组别、指令、排版、评语、参数、摘要与统计可以互查。仅凭摘要无法复原画面、验证评审实际注意了什么或复现主观选择。定位计算用的完整历史实现可由 `git show e1deace:sites/film-room/desk/inspect.cjs` 查看。当前实现多了工作台的分步读数，研究只用当时的定位逻辑。每个候选的中间步骤都由 [回放程序](../blind/check-pixels.cjs)按台账核查，最后的 PNG 回读也在制稿时检查。

在库根目录准备好[验证环境](../../../../README.md)，所有投票和补查结果归档后运行以下命令，无需照片。

```sh
cd photo-tools/research/practice/relight
python3 -m unittest test_study
python3 study.py
python3 retrospective.py
python3 ../sampling/verify.py
python3 ../tradeoffs.py
python3 ../direction.py
node spots.cjs
python3 global-check/audit.py
python3 ../reader/build.py --check
```

若持有相同的授权研究缩图，可用像素复核。每幅图为逐行紧排 RGB，每通道 8 位，无文件头，尺寸与记录完全一致。以 R001 为例，`node check-pixels.cjs R001 < source.rgb` 会核验输入与两份过程中的每一稿。所有票封存后才可对照 `node reference.cjs R001 source.rgb target.rgb`。两份 RGB 的宽高须相同。前者核对是否原样重放，后者说明画面差距。都不给照片打审美分。

[事后核对](retrospective.py)逐次去掉一个评审会话投过的 60 张再看剩下的净胜。把第三轮改配其他轮只为检查结论是否依赖某一批判断，第三轮并未保证换位。另向两种参考显影核对误差、幅度、同图关系。参考用于理解取舍。正式照片仍按[五审](../../../../sites/film-room/desk/review.md)执行。
