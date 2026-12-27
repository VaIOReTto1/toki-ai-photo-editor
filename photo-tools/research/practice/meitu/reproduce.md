# 复核说明

对照来源和方法先读[首测约定](protocol.md)、[留出设计](confirmation-plan.md)、[参考筛查](alignment.md)与[同图补测](transfer/protocol.md)。以下命令从本目录运行。标准检查不下载图片，也不调用美图、网站、相册、AI 模型或任何账号接口。

## 第一层，用仓库文字重算

```sh
TOKI_MEITU_BOOK=1 node --test *.test.cjs
python3 -Werror -m unittest discover -p 'test_*.py'
node audit.cjs
node audit.cjs --reserve
node receipt.cjs
node grey.cjs
node colour-check.cjs
node single-step.cjs
python3 verify.py
python3 verify.py --reserve
python3 diagnose.py
python3 diagnose.py --reserve
python3 counts.py
python3 counts.py --reserve
python3 contrast.py
python3 fallback.py
python3 matched.py
python3 tradeoffs.py
python3 lighting.py
python3 compare_reference.py
python3 cards.py
python3 book.py
python3 followup.py
```

[补测单独复核](transfer/reproduce.md)。查阅页依赖完整四组记录。想从同一原片查看两套方案的提亮叠加与实际字段用量，运行 [lighting.py](lighting.py) 核对[同图明暗](lighting.md)，不读取选票。

- [JavaScript 检查](audit.cjs)对应位置、题目、匿名顺序、选择规则、版面摘要、完整参数段和每组联动。主检验从每张实际展示的两格和位置读取，不能只信汇总的输赢字母。
- [Python 复点](verify.py)独立从对应版面重建原片和备稿身份，把换位后的左右票重新还原。分别核对主试验和留出完整分母，复用的相同画面对不会被拆成额外的票。两者共用锁定的原始文字证据。
- [统计](scores.py)复用已登记的[上一轮估计方法](../selection/analysis.py)。按制稿组的净分做翻号时保留 0 分的组。每个试验只校正本试验主对照。信心不参与加权，分歧不补票。
- [分项](diagnose.py)、[完整计数](counts.py)、[同题明暗](contrast.py)、[留出同区域](matched.py)、[分色与明暗](tradeoffs.py)、[参考距离](compare_reference.py)、[每题说明](cards.py)均从原记录重建。若同一数字仅因小数位显示不同，核对机器记录。程序默认只检查已有报告，不写入更正。文字核对可以证明记录间是否一致，不能证明手机效果或评者是否公允。
- [重算清单](receipt.cjs)将本地重放记录逐单元、逐版面合并，重复记录必须完全一致。只用仓库文字时，核对的是清单、参数与记录的一致性，不会自动重算许可证图片。

### 单段参数的明暗检查

[灰阶脚本](grey.cjs)只用制稿记录、文本摘要、选用标记和统一的合成灰阶。它逐份核对 2,400 段参数的编码和写回值，再检查整套参数与只撤对比度之后的区别。不根据图像偏好打分。可用下方命令核对某份参数的明暗走向，把 M039 和 M 换成要复查的编号与稿次即可。查阅前先确认该稿有导入文本。原片保留时没有参数可测。

```sh
node export.cjs M039 M | node ../../../phone/meitu-meter.cjs -
```

[HSL 检查](colour-check.cjs)另用相同的 147 个合成颜色逐项重算四组 3,000 份文本，核对[相邻色影响](colour-check.md)。它只使用非零 HSL 和其他颜色、亮度参数，未使用实际照片或偏好结果。

[单项脚本](single-step.cjs)另核对全部在两轮都输给原片的例子和固定选例。只读仓库时，核对记录链、逐项设置、完整稿、末步撤销与展示数字。只有下文另给合规缓存的调用才会重算所有单项像素。

### 离线查阅页

[构建程序](book.py)把已复核的文字、数值和单段参数嵌入一个文件。常规验收重读文件，匹配 1,200 张的题号、选稿、总数、目标区与保护区三档读数和实际可复制参数的摘要。模拟页面还会检查调节项非零筛选、组合搜索和复制失败时的手动选择。

如本机另有 Playwright 与 Chromium，运行 `TOKI_MEITU_LAYOUT=1 node --test book-layout.test.cjs` 可在无网络的临时浏览器中追加五种宽度的交互检查。全程只读本地文件，禁用系统剪贴板，页内模拟受限环境。这项检查不调用美图或手机。

## 第二层，有合规研究缓存时重放

本次环境使用 Node 24.22.3、sharp 0.35.5、libvips 8.18.7、DejaVu Sans、Python 3.12.14。标准测试不依赖外部 Python 图像包。核对参考和抽样另用 NumPy 2.3.5、Pillow 13.0.0。需自行具备符合使用条件的相同 RGB 小样和原研究台账。不能仅凭身份编号或摘要还原照片。公开资料仍受[来源限制](../selection/protocol.md)约束，不提供自动抓图或绕开访问条件的工具。

```sh
root=/licensed/research/root
out=$(mktemp -d)
node replay.cjs "$root" 1 25 c j s > "$out/first.json"
node replay.cjs "$root" 26 50 d e k --both > "$out/holdout.json"
node receipt.cjs main "$out/first.json"
node receipt.cjs reserve "$out/holdout.json"
node matched.cjs "$root"
node single-step.cjs "$root"
node references.cjs "$root"
```

[重放器](replay.cjs)先验证输入像素，再重算所有参数、分组轨迹与三档测量，按匿名版面重新渲染并逐格核对。首测与留出分开执行。两组留出原片相同，M 与 N 分别处理，不能合并成 600 张原片。字形或图像库不同可能使整个 PNG 的字节摘要改变。先查原生像素，再查显示格和版面，原摘要不得替换。

重算耗时较长时，可以先用不含阶段字母的命令分段核对调色步骤，再按完整范围加上阶段字母和 `--pages-only` 核对所有页面。留出须保留 `--both`，或分开用默认修订组和 `--control`。把各段 JSON 一起传给相应的 receipt 命令，缺任何一步的复核都会失败。存档清单已存在时逐项比较，不会修改。

[抽样程序](sample_inputs.py)还需要前序所有相关题目的排除记录与向量缓存。输出目录位于仓库外，核对生成的输入表与原表摘要即可。不要把含缓存路径的工作清单或任何图像上传到仓库。

## 复核边界

同模型不同会话可以隔离题面、角色、来源和参数信息，不能模拟独立摄影师群体。摄影师参考只能说明本批参考稿怎样调过。响应模型也只是公开的近似计算。实际手机导入和导出要单独看[实机验证条件](../../../phone/美图实机核对.md)。
