# Motivation · R³ 暂存需求与传输实测

[五页矢量 PDF](motivation.pdf) · [五页 Draw.io](motivation.drawio) · [单图 PDF](pdf/) · [SVG](svg/) · [三倍 PNG](png/) · [可编辑单图](pages/)

## 00　满长轨迹下的 R³ 积压估算

[![三个模型在最大 staleness 为 1、5、15 时的暂存量与单批传输时间](svg/00-r3-backlog.svg)](pdf/00-r3-backlog.pdf)

每批 256 条轨迹，假设每条达到 512K（524,288）个 token。每个策略版本差对应一整批等待消费的轨迹，排除正在训练的一批。最大 staleness 限制策略版本差，实际队列深度还取决于生产和消费速率。图中只计原始路由专家 ID，排除共享专家、其他字段、压缩和重复读取。

| 模型 | 路由层 × 每层选中数 × 字节/ID | 每批 | 5 批 | 15 批 |
|---|---:|---:|---:|---:|
| [Qwen3.5-35B-A3B](https://huggingface.co/Qwen/Qwen3.5-35B-A3B) | 40 × 8 × 1 | 40 GiB | 200 GiB | 600 GiB |
| [Qwen3.5-397B-A17B](https://huggingface.co/Qwen/Qwen3.5-397B-A17B) | 60 × 10 × 2 | 150 GiB | 750 GiB | 2,250 GiB |
| [Kimi K3](https://huggingface.co/moonshotai/Kimi-K3) | (93 − 1) × 16 × 2 | 368 GiB | 1,840 GiB | 5,520 GiB |

两款 Qwen 使用扩展上下文的长度假设。Kimi K3 有 896 个路由专家，使用 16 位整数存储每个 ID。每批原始字节数等于 256 × 524,288 × 每个 token 的路由字节数。单批理想传输秒数为字节数 × 8 ÷（链路 Gbps × 10⁹）。

历史实验 06 的 512 条变长轨迹共 202,971,648 个 token。对应的原始数据对照记录了 64,950,927,360 字节（60.49 GiB）。CP32 压缩基线的 150.00 GiB 包含不同 rank 的重复读取，不能用来估算常驻空间。

## 实验设置

三台 CPU 主机模拟四个角色，Local 与 Trainer 同机，Fast 和 Slow 各占一台。每条合成轨迹含 524,288 个 token，按 35A3B 的形状构造。跨机传输使用 Mooncake TCP。图中机房位置示意相对远近，距离不按比例绘制。链路带宽上限与单向时延为实验配置，耗时和吞吐来自实际传输与校验。各图计时范围不同，均不代表完整训练耗时。文件名沿用实验编号，合订版首页为估算图，后续四页按 (a) 至 (d) 排列。

相同的 256 条轨迹在 12 s 窗口内发布。全部本地和三地分布两次实测，从发布开始到最后一次校验完成分别花费 26.91 s 和 136.62 s。独立 GPFS 写入测试中，四次各写 14.74 GiB，按负载字节数除以写入阶段墙钟时间得到 1,003–1,320 MiB/s。这一范围仅用来比较写入速率。

## 01　更快的第一跳导致绕路

[![绕路的两段传输和四轮耗时](svg/01-write-detour.svg)](pdf/01-write-detour.pdf)

仅考虑写入的实验基线在两个同为 2 ms 的目的地之间选择 Slow，因为 Fast → Slow 的上限为 1,550 MiB/s，高于 Fast → Trainer 的 1,024 MiB/s。随后，Trainer 必须经 128 MiB/s 的链路取回整批数据。四轮共耗时 386.16 s，其中回读和校验占 92.0%。每轮约 11.10 GiB，Trainer 有 12 GiB 可用，虚线表示可写入的内存。若最终由 Trainer 消费，直接写入其内存是否能更早完成整批交付？

## 02　近端能放三批，下一批仍需等待远端

[![不同积压深度下下一批的位置与逐条就绪时间](svg/02-queue-depth.svg)](pdf/02-queue-depth.pdf)

近端容量固定为 768 个槽位。按站点容量比例放置时，积压 5 批和 6 批分别使下一批的 102 条和 128 条样本留在 Slow。两种情况下，本地部分分别在 7.20 s 和 5.99 s 内就绪，全部 256 条完成校验却要等到 141.54 s 和 177.61 s。计时只覆盖已驻留队列中的下一批。

## 03　Trainer 已有副本，仍需跨机房回读

[![Trainer 独享 GPFS 时的远端回读路径与逐条校验进度](svg/03-remote-readback.svg)](pdf/03-remote-readback.pdf)

图中假设 Trainer 独享 GPFS，盘上已有这 256 个对象。近端内存已满时，基线从 Slow 内存取回 44.38 GiB。第一条在 10.77 s 后通过校验，全部完成需要 355.22 s，含 CRC32 的实测吞吐为 127.95 MiB/s，接近 128 MiB/s 的链路上限。

这里取原实验单独计时的远端读取阶段。归档中的备份实验使用共享挂载，图中不采用该阶段的耗时，也不假设其他机房对 Trainer 的磁盘有读写权限。

## 05　近端总额度相同，尾帧落点不同

[![三地的传输路径、剩余额度与两组实测放置选择](svg/05-stranded-space.svg)](pdf/05-stranded-space.pdf)

Slow 保存原始轨迹。图上方的 27.47 GiB 是其 205 GiB 源缓冲池扣除驻留数据后的总余额。下表的 Local 和 Fast 额度按每条轨迹独立分配，两处合计 192 MiB。每组基线放下 160 MiB 的 R3 数据后，两处各剩 16 MiB，均放不下平均 17.54 MiB 的尾帧。两组基线都要从 Slow 取回 4.38 GiB，256 条轨迹的总耗时分别为 54.72 s 和 57.02 s。

每行选用同一额度组合下两次配对测量中整批总耗时较短的一次。Local 和 Fast 各有 96 MiB 时，尾帧放在 Fast。两者分别有 106 和 86 MiB 时，尾帧放在 Local。蓝灰色和浅红色单元格分别给出平均每条轨迹的读取量与剩余额度，Slow 列只列读取量。“Best” 仅限该组实测的两种选择。

## 数据和复现

[observations.json](observations.json) 保存基线读数、链路配置、逐条就绪时刻，以及实验 05 的放置位置与按站点统计的字节数。汇总值取自 `cross-region-rl/01-new-experiments` 的 01、02、03、05 四份 `results.csv` 与第一组的 `waves.csv`。历史实验通过同级 `02-previous-experiments/06-cp-r3/results.csv` 核对 CP32 对照，并从完整归档的 `01-results/tables/02-r3-e2e.csv` 和 `05-evidence/r3/uncut-cp32-raw/routed.json` 交叉验证原始字节数。三地发布与独立写盘数据分别来自 `06-simulation/tables/paced.csv` 与 `fast-gpfs.csv`。原始阶段时间、容量记录和校验事件来自 `cross-region-rl-full-archive/06-simulation/results` 中的对应实验，提取时核对两份记录。曲线的时间戳保留至毫秒，整批耗时取自实验计时器。样本完成时刻属于同一批内的观测。

图件与[已有配图](../../prime-rl-methods/prime-rl-r3-figures/README.md)共用绘图代码和依赖，画布为 680 × 388，PNG 为 2040 × 1164。矢量 PDF、SVG 和 PNG 中的曲线逐条绘制。Draw.io 对不足一个绘图单位的密集点会自动简化，图 02、03 的可编辑曲线使用实际就绪时刻中的代表点，保留各段等待的起止位置。

在本目录运行 `python3 build.py` 可用已提交的数据重建五张图。若两份实验归档均可用，可先执行以下命令重新核对并提取读数。

```sh
python3 extract.py /path/to/cross-region-rl/01-new-experiments /path/to/cross-region-rl-full-archive/06-simulation
```
