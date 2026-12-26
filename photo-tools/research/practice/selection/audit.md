# 复核底稿选择试验

[事前方案](protocol.md) · [制稿说明](method.md) · [步骤参数](parameters.md) · [复选问题](choose.md) · [局部取舍](local.md) · [两格验收](judge.md) · [三格排序](rank.md)

## 记录范围

- 本次问题是在候选相同的条件下，换一种选法是否更好。研究文件与私照工作台分离。只使用有研究许可的公开缩图，保留引用、指令、匿名选择、统计和文件摘要。仓库不含研究图片。每个新评审会话只看分配的匿名画面和本轮问题，不见其他人的判断。会话相互隔离，基础模型相同。结论不能外推成用户的选择。
- 识别号从 G001 至 G600。`inputs.tsv` 给出原数据库来源编号、抽样标签、旧图相似度筛查最大值和两个摘要。`grid` 用 96×96 RGB BOX，仅用于去重。`pixels` 对解码后的研究数组计算 SHA-256。使用者须另行取得符合许可条件的图像。不能把同一编号的另一次 RAW 显影或网站小图视为相同像素。
- 原图观察、抽样、制稿、选稿和验收各有不同作用。手写说明可能有误，初始标注可能落在错误区域。优先查当时的摆位、真实变化和能推翻解释的画面细节。数字不能证明作者心理或审美高低。

## 从编号到实际选择

以 G001 为例。编号减 1 后整除 24 再加 1，就是制稿组号 01。一个组有 4 页，每页 6 张。先看原片，做两份全局稿，看三幅选出初选。完成 24 张后再换顺序、改代号回看。

| 文件 | 如何读 |
| --- | --- |
| `authors/01.jsonl` 至 `25.jsonl` | `intent` 原图观察，`regions` 为目标、参照、保护三处百分比框。`first` 表示两组手写值分别落在哪个字母。`options.O/A/B` 保存原片和两个方向，每份都带简写、编译参数、实际改动步骤与输出摘要。`initial` 用 OAB，`self` 用 XYZ。 |
| `boards/authors.jsonl` | `g` 原片、`p` 初选、`h` 换位回看。按 `team + step + ids` 对应当时的题目。每一格都有标题、解码像素摘要和展示像素摘要。最后一项不含题号。 |
| `votes/c.jsonl`、`boards/c.jsonl` | 两轮复选。若 `order=BAO`，画面从左往右 X 对应 B、Y 对应 A、Z 对应原片 O。T 为无唯一首选。 |
| `choices.jsonl` | [固定规则](policy.cjs)的 P、H、D。两人不同意，D 保留初选。不得自行用第三票破局。 |
| `local.jsonl`、`boards/local.jsonl` | 每个输入被选中的每份不同底稿只做一次。`l` 看底稿，`s` 复核局部。此页中 B 固定表示关局部，L 表示开局部，与 OAB 的 B 不同。第三格只标变化位置。记录未试、试后撤销及保留，实际记录有变化时才能保留。 |
| `trials.jsonl`、`assignment.jsonl` | 每个输入四行。底稿或成片相同记 `same`，只在显示时一致记 `display`，不出题。其余按[安排程序](design.cjs)去除重复比较，保留编号和两个回合左右位置。 |
| `votes/u.jsonl`、`votes/f.jsonl` | 全局底稿和确认局部后分别验收。此处 A 是左格、B 是右格，先用该票的 `order` 还原，再和初选或改选核对。配套展示摘要在 `boards` 的同名文件中。 |
| `outcomes.jsonl`、`results.json` | 按题还原的 W 改选胜、L 初选胜、T 同票平手、R 同票全退、split 未一致。四项主检验只读这两轮，不读取排序。 |
| `votes/r.jsonl`、`boards/r.jsonl` | 独立三格排序。先还原 XYZ 对应的画面，再处理并列。未进入主评分。 |
| `observations.jsonl`、`secondary.json` | 从相同源数组定位画面和框。全幅 `range` 为 5%、50%、95% 分位，局部的 `lo/mid/hi` 为 10%、50%、90% 分位。`gap` 在原图两端选定同一批像素，对比其亮暗距离。`edge` 是邻近明度之差，不能用作锐度排名。[口径](secondary.md)只作解释。 |

## 不需要照片的检查

在本目录执行以下命令，读取纯文本记录，重新生成主结果和辅助统计，检查每一票对应的画面、题序、摆位与基准。`--check` 不覆盖文件。

```sh
python3 -m unittest test_analysis test_verify test_cards test_report
node --test policy.test.cjs design.test.cjs
python3 verify.py
python3 describe.py --check
python3 report.py --check
python3 cards.py --check
```

分段核对可以使用 `python3 verify.py --through authors`、`choose`、`local`、`assignment`、`main`。每一阶段累加前面的检查。主结果在第三方排序之前即可算出。[统计程序](analysis.py)与[两种规则](policy.cjs)随事先登记保存。

## 有相同许可像素时的复查

先按项目根目录说明装好 Node 依赖。在当前目录运行 `node reproduce.cjs G001 < /path/to/G001.rgb`。需要完全相同的按行 8 位 RGB 字节，不含头部、ICC 或行间填充。程序会拒绝错误输入，核对每次显影的步骤、全局稿、撤回和保留的局部、实际显示块和变化位置。不会下载、写出或发布图像。使用其他 libvips 或不同版本时，重采样可能有差异。检查原始字节再检查展示块，不以更改记录解决版本差异。

展示时常规缩图放在 268×268 的等大方框内，单幅观察用 330×330。摘要是[显示程序](display.cjs)从实际合成页读回并核对的像素。纯文字可以还原每一处关系，不能从摘要还原原始照片，也不能直接检验在场人员是否认同审美判断。
