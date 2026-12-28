# Prime-RL R3 配图

[完整策略周期](overview/prime-rl-overview.pdf) · [18 张分图 PDF](prime-rl-methods.pdf) · [可编辑的 Draw.io 合订本](prime-rl-methods.drawio) · [总览源文件](overview/prime-rl-overview.drawio)

[![生成、编码、放置、读取和权重回传](overview/prime-rl-overview.svg)](overview/prime-rl-overview.pdf)

图形样式参考 `experiment` 分支提交 `bca6792` 的图 2、5 和 6。整组使用 DejaVu Sans，浅灰细线表示分隔或刻度，灰黑色表示对照，深红色标记需要比较的路径、差值或共享帧。点形、斜纹和文字在灰度打印时仍能区分各组。分图按 680 单位宽的单栏设计，总览按 1080 单位宽的双栏设计。字号为 16–21 个绘图单位，最小字号按论文单栏折算约为 5.7 pt。

总览中，黑色实线表示 R3，灰色虚线表示控制消息，深红粗线表示权重回传。Master 只交换控制消息。每个块在中间的三条候选路径中选一条。下方展示离线计划中第 1 号块的广播树。总览把不同实验的机制放在一起解释，各项数值的来源见下文。

## 六篇论文里最有用的画法

信息密度取决于同一组图元能表达多少关系。比如把两个广播块的四个站点固定在相同位置，读者便可直接比较父节点。把两个 slow 节点接到同一条缓冲区时间线上，又能解释为什么第二块要等第一块发完。拓扑负责表达依赖，长度负责表达数量，颜色用于识别对象。三者分工清楚，图里就可以少放几段解释。

| 论文 PDF 与图号 | 阅读时关注的机制 | 在本组配图中的应用 |
|---|---|---|
| [DynaRL，OSDI 2026](https://www.usenix.org/system/files/osdi26-wang-yuanqing.pdf) 图 6、9、13 | 状态上报与资源调整组成闭环。三种执行方式沿同一时间轴展示资源如何转移。 | [01B](svg/01B-sites-design.svg) 从配额分发、并行生成到训练汇合，再由权重就绪回到下一周期。在同一行对照总吞吐和单卡效率。 |
| [RobustRL，v1](https://arxiv.org/pdf/2512.22492v1) 图 4、6、7、9 | 顺序编号串起角色间的操作。故障判断、处理策略与常规工作各有明确含义，更新完的接收端又可作中继。 | [01A](svg/01A-sites-motivation.svg) 保留每台机器内的 TP2 配对，用两部分分别标出 R3 转发量和权重反向速率。[07B](svg/07B-broadcast-design.svg) 用同一站点展示接收与转发两种角色。 |
| [RLinf，v2](https://arxiv.org/pdf/2509.15965) 图 4、6、7、9 | 将执行流映射到 worker、设备和时间。相同阶段沿泳道移动就能看出流水重叠。 | [03A](svg/03A-pipeline-motivation.svg) 和 [03B](svg/03B-pipeline-design.svg) 对齐读、解码、就绪三行和 0–6 时隙，A/B/C 的颜色跨行保持一致。 |
| [AuroraRL，v2](https://arxiv.org/pdf/2602.11456) 图 5、6、7、10、11 | 两种反向流量可复用节点。编码图追踪具体整数，时序图追踪具体分段，大小与耗时另行度量。 | [02A](svg/02A-codec-motivation.svg) 和 [02B](svg/02B-codec-design.svg) 跟踪同一行 ID 的槽位、排序和转置。总览用不同线型分开控制流与载荷。 |
| [RollArt，OSDI 2026](https://www.usenix.org/system/files/osdi26-gao.pdf) 图 7–9 | 资源、数据和控制有各自的角色。样本缓冲区与模型更新形成两种方向不同的依赖。 | [05A](svg/05A-storage-motivation.svg) 和 [05B](svg/05B-storage-design.svg) 让 Master 位于控制路径，源端、各级中继和读取端直接相连。每条路径同时给出余量、速率及分跳时间。 |
| [TrainMover，OSDI 2026](https://www.usenix.org/system/files/osdi26-lao.pdf) 图 3–6 | 保留角色和位置，区分准备、切换与继续执行。跨阶段连接显示哪些状态得以复用。 | [07A](svg/07A-broadcast-motivation.svg) 的斜纹标出同时驻留的区间。[07B](svg/07B-broadcast-design.svg) 用两棵树共用的时间轴表示 slow 的缓冲区，109.327 ms 是两次占用的交接点。 |

以上依据六份 PDF 的正文、图内文字、图例与图注整理。字体和色值取自本项目实验图，线宽按印刷尺寸调整。原论文没有打包。

## 如何核对数据

- [01A](svg/01A-sites-motivation.svg) 中深红色标记分段转发的 R3 流量，单位为 MiB。上下两部分分别标出正反方向速率，单位为 Gbit/s。图中补充的反向速率及 fast → local 流量来自[同一部署的拓扑记录](https://github.com/weierkeji/prime-rl-sii/blob/9863fb15596cd53fd98e8d123bcbd3ada756ae66/dev/setup/qwen36-r3-rdma/12tp2-topology/README.md)。01B 下半部分是另一组全 H200 对照。
- [02B](svg/02B-codec-design.svg) 中每帧按层连续存放。反转置恢复 token 位置，原始专家槽位次序已丢失。三组压缩率使用同输入对照。03A 的秒数为累计工作时间，03B 的重叠是八个进程的区间并集。上方等宽时隙只表达依赖，不能据此推断实测速比。
- [04A](svg/04A-cp-motivation.svg) 与 [04B](svg/04B-cp-design.svg) 固定切点 29、62、95，逐条连线表示不同 rank 对完整帧的请求。每个取回帧内的斜纹按该帧被丢弃行的比例绘制。[04C](svg/04C-cp-boundaries.svg) 共用中间帧轴，[04D](svg/04D-cp-overread.svg) 枚举 CP32 全部 64 帧，[04E](svg/04E-cp-extremes.svg) 放大一次跨帧读取，[04F](svg/04F-cp-prefixes.svg) 跟踪切点穿过帧边界时的计数。采用 packed 连续分区。
- [05A](svg/05A-storage-motivation.svg) 与 [05B](svg/05B-storage-design.svg) 比较 96 MiB 整块与两个 48 MiB 分块。下方分跳时间条分别以 968 ms 和 122 ms 为满刻度。84.2% 是空队列、独立链路下的预计到达时间降幅，不能外推为训练提速。
- [06A](svg/06A-routing-motivation.svg) 两组时间各以对应的直连时间为满刻度。[06B](svg/06B-routing-design.svg) 的交点按图上舍入后的 333.6 − 263.8 得到约 69.8 ms。100 ms 为假设的额外排队时间。
- [07B](svg/07B-broadcast-design.svg) 的内存条表示整个计划的峰值与预算。底部左列为仿真毫秒数，右列为四机 TCP 测量的中位秒数。固定树与调度树的实测样本范围有重叠。

## 文件与复现

每张图均提供 [矢量 PDF](pdf/)、[SVG](svg/)、[三倍 PNG](png/) 与 [Draw.io](pages/)。[总览](overview/) 单独存放。单图编号沿用正文链接。图中英文标签与四份英文说明保持一致。

依赖包括 Python 3.10 及以上、Pillow、DejaVu Sans、Fontconfig、librsvg、Cairo 和 Poppler 命令行工具。建议安装 pikepdf，以便在导出时清除不透明页面的透明度组和创建日期。论文只需现成的 PDF，编译时无需安装绘图依赖。

在本目录运行以下命令可重建 18 张分图、独立总览和三份压缩包。重建会覆盖生成文件，手工调整的 Draw.io 请先另存。

```sh
sh src/build.sh
python3 src/check.py
```

`src/diagram.py` 与 `src/dense.py` 定义图形和排版，`sites.py`、`codec.py`、`packed.py`、`transport.py` 分别负责站点、编码与流水线、CP 分区和传输，`overview.py` 生成总览。`figures.py` 固定合订本页序，供旧稿按页引用。主稿按文件名引用单图 PDF。

检查脚本核对可编辑元素、SVG 标签、内嵌字体、图像尺寸、合订本页序、CP 请求数量和四份说明文档的链接。说明文档从上一级目录或同级论文仓库的 `prime-rl-methods/` 读取。`prime-rl-methods.zip` 包含说明、源代码和全部正式图件，`prime-rl-r3-png.zip` 包含 19 张正式 PNG，`prime-rl-r3-all-png.zip` 还包含 18 张校样。
