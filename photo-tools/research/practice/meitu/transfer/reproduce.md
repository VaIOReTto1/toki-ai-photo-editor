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
python3 -Werror -m unittest test_transfer
```

1. [重建清单](frame.py)仅按原题号与前一轮入选记录求补集。先确定摘要和制稿说明不变，核对上轮 P 对应的输入像素。不能根据选票或结果换人换题。
2. [版面核验](audit.cjs)复用前一试验的核验方法，读取本组的作者、三档响应、操作、独立复选与换位成对票。复选与初选比较同一对画面时复用原票。每个会话都看不到同一原片的第二道验收题。复核同时验证每份完整参数的本地解析、格式和摘要。
3. [Python 复核](results.py)从版面所在格的像素摘要独立还原每双票和完整分母，验收结果对不上会中止。统计[沿用上轮算法](../../selection/analysis.py)，分来源与初选仅描述。
4. [逐题页面](writeup.py)核对上轮输入、初选稿和同帧测量。试验先看图写定措施，分组数值按固定顺序重算，并显示整段里单独关闭一组的效果。改动为模型响应，不代表手机里的实际变化。[明暗与颜色复核](exposure.py)仅解释同一位置的变化，不计作新试验。[换稿复核](transitions.py)把相同对手下的结果变化与总净胜数对账，补列按明暗分组的描述。查阅页合并各批但分别标明比较对象。
5. 如另有合规的相同小样，在[原试验相同环境](../reproduce.md)可用以下命令重放。原生像素与实际展示格都要一致。重算需要几分钟，生成的只是外部核验文件。现有凭据只核对，不改写。

```sh
root=/licensed/research/root
out=$(mktemp -d)
node replay.cjs "$root" > "$out/steps.json"
node replay.cjs "$root" 1 25 c j > "$out/views.json"
node receipt.cjs "$out/steps.json" "$out/views.json"
```

不提供任何来源图。资料受[原研究数据约定](../../selection/protocol.md)限制。未经真实软件回读，不能把实验段落当作手机效果相同的预设。
