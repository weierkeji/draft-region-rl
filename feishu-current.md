# Introduction and related work

### Introduction and related work

面向智能体的强化学习后训练（agentic RL）需要模型在多轮环境交互中学习完成任务。训练系统通常针对同一任务采样多条交互轨迹，智能体在每一轮根据已有观察选择动作、调用工具，再依据环境反馈决定下一步。例如，软件工程（SWE）智能体需要多轮阅读代码、修改文件，并根据工具和测试返回的结果继续生成。随着参与训练的任务增多、每个任务的采样次数增加以及交互轨迹延长，在给定时间内完成rollout所需的推理算力也随之增长。

然而，单个数据中心的扩容受到供电、散热和高端 GPU 供给的限制[1]，很难在一处集中获得大规模高端 GPU 集群；而其他地区却可能仍有空闲 GPU。由于不同轨迹能够在独立环境实例中执行，一种自然的扩容方式是将训练器保留在本地，把部分rollout任务交给远端 GPU。跨区部署也改变了rollout任务的执行条件。不同机房的 GPU 可能具有不同的生成吞吐，远端副本还需通过带宽有限且可能发生拥塞的广域网接收策略权重，并还需将trajectory和远端计算的reward传回训练端。若 MoE 训练采用 rollout router replay，还需回传rollout时记录的专家选择。

因此，将部分rollout任务交给远端 GPU能否加快训练，取决于它们能为本地节省多少排队时间，以及等待策略权重、重算未命中的前缀和回传rollout结果等开销会使训练数据何时到齐。即使更多trajectory能够并行生成，训练侧仍可能比仅使用本地 GPU 时更晚收齐所需数据，从而推迟下一次策略更新。由此产生了一个调度问题：给定本地训练资源和一批可用的远端 GPU，应当启用哪些远端副本、将哪些采样任务交给它们，才能缩短完成相同次数策略更新所需的时间，提高RL端到端的吞吐？



为提高强化学习后训练的效率，已有研究在作业部署前为训推搜索合适的设备分配与并行方案。HybridFlow [2]根据各模型的计算负载，决定哪些模型共享 GPU、各自分配多少设备，并选择相应的并行策略。ReaL [3]将搜索细化到单次模型调用，在考虑计算和参数重分布开销的基础上，为不同调用选择设备和并行方式。不过，这些方法主要面向高速互连的同构 GPU 集群。当可用 GPU 分散在多个数据中心时，各地设备的算力和显存容量都不同，策略权重的分发和采样结果的回传还需经过带宽有限的广域网。因此，面对跨数据中心环境中的硬件差异，这些方法就难以奏效。部署前需要进一步判断，哪些远端 GPU 带来的采样加速足以抵消未能与计算重叠的跨区通信开销，从而缩短端到端训练时间。 

另一些工作直接研究异构资源和广域网条件下的 RL 训练。

HetRL [4]根据 GPU 性能和网络条件，在部署前搜索各训练阶段的设备分配与并行方案，以联合优化整轮迭代时间。其代价模型用输入输出长度和微批数量估算 rollout 耗时，但在多轮 agentic RL 中，即使 GPU 配置和轨迹长度相同，下一轮推理何时能开始，仍取决于工具何时返回，以及目标副本能否复用已有前缀。因此，仅靠HetRL的耗时建模方式难以判断，在给定的 GPU 配置下，哪些轨迹留在本地、哪些派往远端能让训练侧更早获得所需数据。

AuroraRL [5]通过稀疏权重增量和区域内转发降低跨区同步开销，再按照各副本近期的生成吞吐分配请求。即使远端配额相同，整组派发可以复用同题前缀，而拆出某题的最后一条轨迹，则可能因远端重算前缀而推迟整组交付。此外，AuroraRL 将 rollout 样本回传视为小流量，主要优化从训练端到采样端的权重分发。若 MoE 训练启用 rollout 路由重放，远端还需回传大小不可忽略的逐 token、逐 MoE 层的专家选择。即使rollout和reward均已完成，训练侧仍可能因路由记录等尚未到齐而等待。





[1] Ting Liu, Qinghua Wu, Jun Zhou, Yuan Sun, Jingbin Yang, Jinglei Pei, Chen Zhang, Heng Pan, Zhenyu Li, and Yunjie Liu. “GeoOrchestra: Orchestrating Heterogeneous Geo-Distributed Training with Network-Aware Scheduling.” Proceedings of the ACM SIGCOMM 2026 Conference, 2026, pp. 1095–1108.

[2] Guangming Sheng, Chi Zhang, Zilingfeng Ye, Xibin Wu, Wang Zhang, Ru Zhang, Yanghua Peng, Haibin Lin, and Chuan Wu. “HybridFlow: A Flexible and Efficient RLHF Framework.” Proceedings of the Twentieth European Conference on Computer Systems (EuroSys ’25), 2025, pp. 1279–1297.

[3] Zhiyu Mei, Wei Fu, Kaiwei Li, Guangju Wang, Huanchen Zhang, and Yi Wu. “ReaL: Efficient RLHF Training of Large Language Models with Parameter Reallocation.” Proceedings of Machine Learning and Systems, vol. 7, MLSys 2025.

[4] Yongjun He, Shuai Zhang, Jiading Gai, Xiyuan Zhang, Boran Han, Bernie Wang, Huzefa Rangwala, and George Karypis. “HetRL: Efficient Reinforcement Learning for LLMs in Heterogeneous Environments.” Proceedings of Machine Learning and Systems, vol. 8, MLSys 2026.

[5] Chaoyi Ruan, Geng Luo, Xinyi Wan, Long Zhao, Qinghe Wang, Jiaan Zhu, Duling Xu, Guanbin Xu, Dehui Wei, Xiang Liu, Cheng Li, Haifeng Sun, Liang Luo, Congcong Miao, and Jialin Li. “Hold On Loosely: Fast, Fault-Tolerant, and Cost-Efficient Reinforcement Learning over Decentralized Network.” 24th USENIX Symposium on Networked Systems Design and Implementation (NSDI ’27)







The question here is that the amount of MoE replay traffic is still very gentle. # of tokens \* # number of layers \* number of experts \* top-K \* 2Bytes = several hundreds of Gigabytes? 



100000 tokens \* 80 layers \* 512 experts \* 8 \* 2B /1000000000 = 100GB (normally we do not need this token routing information).  but is necessary to guarantee the stability of RL training. AuroraRL does not consider this complicated MoE RL training across decentralized datacenters.  (information compression) 



Optimal compression algorithm is needed. 
