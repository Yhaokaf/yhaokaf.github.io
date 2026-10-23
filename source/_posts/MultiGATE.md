---
title: MultiGATE
tags: [空间转录组,多模态整合,GAT]
date: 2025-10-25
updated: 2025-10-25
categories: [paper reading]
cover: /images/model/MultiGATE/image-20251025113931777.webp
mathjax: true
---
# MultiGATE空间转录组多模态整合
## 文章简介
- **标题**: MultiGATE: integrative analysis and regulatory inference in spatial multi-omics data via graph representation learning
- **作者**: 香港中文大学林志翔与香港科技大学楊燦团队。
- **发表会议/期刊**：Nat Com.
- **年份**: 2025
- **链接**：[MultiGATE](https://www.nature.com/articles/s41467-025-63418-x)


## 内容概述

**研究目标：**
 MultiGATE旨在整合**空间多组学（spatial multi-omics）**数据（如RNA+ATAC、RNA+Protein、RNA+Metabolomics），同时：

1. 生成空间像素的低维表示（embedding）以用于聚类与可视化；
2. 推断跨模态（cross-modality）调控关系，如**peak–gene**、**protein–gene**和**TF–gene**关联。

**核心创新点：**

- 提出一个**两层图注意力自编码器（two-level Graph Attention Autoencoder, GAT-AE）**：
  - **第一级：跨模态注意力机制（Cross-Modality Attention）** —— 捕获不同分子模态间的调控关系；
  - **第二级：模态内注意力机制（Within-Modality Attention）** —— 融合空间邻域信息，使相邻像素的表示更平滑、更一致。
- 引入 **CLIP 对比损失（Contrastive Language-Image Pretraining Loss）**，对齐不同模态的embedding空间。



## 主要挑战与创新应对

| 挑战                 | MultiGATE 的解决方案              |
| -------------------- | --------------------------------- |
| 模态间特征异构       | 跨模态图注意力机制自适应融合      |
| 空间邻域一致性       | 模态内空间图注意力平滑嵌入        |
| 调控关系推断依赖先验 | 引入基因组距离先验 + 学习式注意力 |
| 模态间对齐困难       | CLIP 对比损失统一潜空间           |


## 模型架构
![MultiGATE](/images/model/MultiGATE/image-20251025113931777.webp)

### 1️⃣ 跨模态注意力机制

首先，模型对任意两个特征 $f$ 和 $g$ 计算未归一化注意力分数：

$$ 
e_{fg} = \sigma\!\left( \mathbf{v}_1^\top \mathbf{X}_{(f)} + \mathbf{v}_2^\top \mathbf{X}_{(g)} \right) 
$$ 

其中 $\mathbf{v}_1$ 和 $\mathbf{v}_2$ 是可学习参数。
 接着引入基因组距离先验，距离越远，连接权重越弱：

$$
A_{fg} = \exp\!\left(- \left(\frac{\mathrm{dist}_{fg}+\text{bp\_width}}{\text{bp\_width}}\right)^{0.75}\right), \quad \text{bp\_width} = 400
$$

利用距离先验与注意力打分共同确定最终的跨模态注意力权重：

$$
\mathrm{att}_{fg}=A_{fg} \cdot\frac{\exp(e_{fg})}{\sum_{h\in \mathcal{A}_f} A_{fh}\exp(e_{fh})}
$$

得到融合后的跨模态特征表示：

$$
\mathbf{X}^{\star}_{(f)}=\sigma_1\!\left(\sum_{g\in \mathcal{A}_f}\mathrm{att}_{gf}\,\mathbf{X}_{(g)}+\mathrm{att}_{ff}\,\mathbf{X}_{(f)}\right)
$$

------

### 2️⃣ 模态内空间注意力机制

在第二层，MultiGATE 使用空间邻接图 $S$，聚合相邻像素的信息。
 对于模态 $k$（如 RNA 或 ATAC），第 $l$ 层更新规则为：

$$
\mathbf{x}^{(l)}_{k,i}=\mathrm{ELU}\!\left(\sum_{j\in \mathcal{S}_i}
\mathrm{att}^{(l)}_{ij}\,\mathbf{W}^{(l)}_k\,\mathbf{x}^{(l-1)}_{k,j}
\right)
$$

邻域注意力得分计算如下：

$$
e^{(l)}_{ij}=\sigma\!\left(\mathbf{v}_{\text{self}}^\top \mathbf{W}^{(l)}_k \mathbf{x}^{(l-1)}_{k,i}+\mathbf{v}_{\text{nei}}^\top  \mathbf{W}^{(l)}_k \mathbf{x}^{(l-1)}_{k,j}\right)
$$

归一化操作为：

$$
\mathrm{att}^{(l)}_{ij}=\frac{\exp(e^{(l)}_{ij})}{\sum_{d\in \mathcal{S}_i}\exp(e^{(l)}_{id})}
$$

------

### 3️⃣ 解码与参数共享

为避免过拟合，解码器与编码器参数对称且共享：

$$
\widehat{\mathbf{W}}^{(l)}_k=(\mathbf{W}^{(l)}_k)^\top, \quad\widehat{\mathrm{att}}^{(l)}_{ij}=\mathrm{att}^{(l)}_{ij}
$$

模态内解码层更新为：

$$
\widetilde{\mathbf{x}}^{(l-1)}_{k,i}=\mathrm{ELU}\!\left(\sum_{j\in\mathcal{S}_i}\widehat{\mathrm{att}}^{(l-1)}_{ij}\,\widehat{\mathbf{W}}^{(l)}_k\,\widetilde{\mathbf{x}}^{(l)}_{k,j}\right)
$$

最终跨模态重构输出为：

$$
\widehat{\mathbf{X}}_{(f)}=
\mathrm{ELU}\!\left(
\sum_{g\in \mathcal{A}_f}\widehat{\mathrm{att}}_{gf}\,\widetilde{\mathbf{X}}_{(g)}
+\widehat{\mathrm{att}}_{ff}\,\widetilde{\mathbf{X}}_{(f)}
\right)
$$

## 损失函数

MultiGATE 的损失函数由两部分组成：
 ① 重构损失（Reconstruction Loss）；② CLIP 对比损失（Contrastive Loss）。

------

### 1️⃣ 重构损失

该部分用于确保模型能够重建原始输入：

$$
L_{\text{recon}}=\sum_{i=1}^{N}\left\|\mathbf{X}_{1i}-\widehat{\mathbf{X}}_{1i}\right\|_2^2+\sum_{i=1}^{N}\left\|\mathbf{X}_{2i}-\widehat{\mathbf{X}}_{2i}\right\|_2^2
$$

------

### 2️⃣ CLIP 对比损失

该部分用于对齐不同模态的嵌入空间。
 首先定义模态投影与相似度：

$$
\mathbf{f}_i=\mathbf{M}_1^\top \mathbf{z}_{1i}, \quad
\mathbf{g}_i=\mathbf{M}_2^\top \mathbf{z}_{2i}, \quad
\mathrm{sim}(\mathbf{u},\mathbf{v})=\frac{\mathbf{u}^\top\mathbf{v}}{\|\mathbf{u}\|\|\mathbf{v}\|}
$$

CLIP 对比损失为：

$$
\begin{aligned}L_{\text{CLIP}}=&-\frac{1}{2N}\sum_{i=1}^N\log\frac{\exp\!\left(\mathrm{sim}(\mathbf{f}_i,\mathbf{g}_i)/T\right)}{\sum_{j=1}^N \exp\!\left(\mathrm{sim}(\mathbf{f}_i,\mathbf{g}_j)/T\right)}\\&-\frac{1}{2N}\sum_{i=1}^N\log\frac{\exp\!\left(\mathrm{sim}(\mathbf{g}_i,\mathbf{f}_i)/T\right)}{\sum_{j=1}^N \exp\!\left(\mathrm{sim}(\mathbf{g}_i,\mathbf{f}_j)/T\right)}\end{aligned}
$$

------

### 3️⃣ 总损失

最终模型优化目标为：

$$
L = L_{\text{recon}} + \lambda\, L_{\text{CLIP}}
$$

------

### 训练设置

- 优化器：Adam
- 学习率：$1\times10^{-4}$
- 权重衰减：$1\times10^{-4}$
- 激活函数：跨模态层使用 ReLU，空间层使用 ELU
- 迭代次数：1000
- 潜在维度：$d=30$



## 数据集

- Human hippocampus（ATAC + RNA）
- Mouse brain (P22)（ATAC + RNA）
- SPOTS mouse spleen（RNA + Protein）
- Slide-tags melanoma（ATAC + RNA）
- Human breast cancer（RNA + Protein）
- Mouse brain metabolomics（RNA + Metabolite）
