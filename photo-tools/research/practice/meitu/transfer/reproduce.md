# 同图补测的复核顺序

在本目录执行。先看[题组约定](protocol.md)。标准复核只需要完整仓库和项目依赖。没有照片和应用账号也能对照版面位置、段落、测量、统计以及选例。下列命令不改变结果。

```sh
python3 frame.py
node audit.cjs
python3 results.py
node receipt.cjs
python3 writeup.py
python3 exposure.py
python3 transitions.py
node probe.cjs
node probe.test.cjs
python3 case_review.py
python3 small_step.py
python3 -Werror -m unittest test_transfer test_review
```

1. [重建清单](frame.py)仅按原题号与前一轮入选记录求补集。先确定摘要和制稿说明不变，核对上轮 P 对应的输入像素。不能根据选票或结果换人换题。
2. [版面核验](audit.cjs)复用前一试验的核验方法，读取本组的作者、三档响应、操作、独立复选与换位成对票。复选与初选比较同一对画面时复用原票。每个会话都看不到同一原片的第二道验收题。复核同时验证每份完整参数的本地解析、格式和摘要。
3. [Python 复核](results.py)从版面所在格的像素摘要独立还原每双票和完整分母，验收结果对不上会中止。统计[沿用上轮算法](../../selection/analysis.py)，分来源与初选仅描述。
4. [逐题页面](writeup.py)核对上轮输入、初选稿和同帧测量。试验先看图写定措施，分组数值按固定顺序重算，并显示整段里单独关闭一组的效果。改动为模型响应，不代表手机里的实际变化。[明暗与颜色复核](exposure.py)仅解释同一位置的变化，不计作新试验。[换稿复核](transitions.py)把相同对手下的结果变化与总净胜数对账，补列按明暗分组的描述。查阅页合并各批但分别标明比较对象。
5. [逐张复看](review.md)在主结果之后另做。先写下[300 条初看意见](review.jsonl)并固定文件摘要，再逐条查当时入选的字段与数值。[单项检查](probe.cjs)对 286 份确实使用了参数的稿子逐一核对，14 张保留原片。没有图像时核对记录与原始复选、测量范围、摘要及数值边界。[复看报告](case_review.py)重算表格，并检查[后续修正](cautions.json)。初看与修正都不回写原选票。
6. [单项归零记录](probe.jsonl)的 mild、base、strong 对应三档假设响应。每档记录归零后的 RGB 摘要与三个框的原始读数。每个像素取归零前后 R、G、B 三通道绝对差中最大的一个，单位为 8 位编码级。`whole` 依次是发生变化的像素数、所有像素的最大通道差之和、其中最大的差、差至少为 3 的像素数。`shifts` 在目标、参照和保护框分别记录前两项。`areas` 按同一框顺序，字段顺序见 [small 函数](../evidence.cjs)。
7. [小步回调](small-step.md)只在看过归零结果后另做，沿用同一批输入与复选。按[选取与步长说明](small-step-plan.md)，161 张每档共 339 次减量。[逐项记录](small-step.jsonl)中每档的行序与 `fields` 相同。每行先给减量后的 RGB 摘要，再给目标平均亮度、目标明暗距、保护平均亮度、保护明暗距，保留三位小数。表中差值用改后减原先的复选模拟。[复核程序](small_step.py)核对步长、取值、原稿与表格。两次事后检查都没有新增盲测图或投票。
8. 如另有合规的相同小样，在[原试验相同环境](../reproduce.md)可用以下命令重放。原生像素与实际展示格都要一致。重算需要几分钟，生成的只是外部核验文件。现有凭据只核对，不改写。

```sh
root=/licensed/research/root
out=$(mktemp -d)
node replay.cjs "$root" > "$out/steps.json"
node replay.cjs "$root" 1 25 c j > "$out/views.json"
node receipt.cjs "$out/steps.json" "$out/views.json"
node probe.cjs "$root"
node small-step.cjs "$root"
```

不提供任何来源图。资料受[原研究数据约定](../../selection/protocol.md)限制。未经真实软件回读，不能把实验段落当作手机效果相同的预设。
