---
title: "Nature 系列生信×深度学习速递 (2026-12-03)"
date: 2026-12-03 10:37:39
updated: 2026-12-03 10:37:39
categories: ["paper reading", "Nature速递"]
tags: ["Nature速递", "Deep Learning", "Bioinformatics", "single-cell", "spatial"]
cover: /images/backgr.webp
---

本期自动检索 PubMed 过去 **4** 天内新增（并自动去重）的 **7** 篇 Nature 系列深度学习生物信息学文献，按个人关注方向命中度降序排列。

- **期刊分布**：Nat Mach Intell (3)、Nat Methods (2)、Nat Commun (2)
- **命中重点方向**：`single-cell` (2)、`spatial` (1)

---

### 1. [Mechanism-grounded RNA velocity: from kinetic models to deep learning and foundation models.](https://doi.org/10.1038/s41592-026-03387-1)

- **期刊**：Nat Methods (2026 Nov 27) | **命中方向**：`spatial` `single-cell`
- **原文关键词 / MeSH**：None
- **摘要**：Single-cell RNA sequencing offers unprecedented resolution of cellular states but captures only a static snapshot. RNA velocity addresses this limitation by estimating the instantaneous rate of gene expression change using spliced and unspliced mRNA, thereby revealing the direction of a cell's transcriptional dynamics. Since its debut, diverse computational frameworks have been developed, ranging from deterministic ordinary differential equation models to probabilistic and deep learning-based approaches. However, robust inference remains challenging due to simplified kinetic assumptions, limited consideration of gene regulatory networks and insufficient incorporation of developmental trajectory constraints. We review recent developments in RNA‑velocity inference, comparing core assumptions and computational strategies. We further outline paths toward mechanism-grounded RNA velocity, which integrates gene regulatory knowledge, developmental trajectory constraints, spatial context and emerging single-cell foundation models. These advances promise greater accuracy, robustness and biological interpretability, expanding RNA velocity's utility for dissecting disease mechanisms in complex tissues.

### 2. [A measurement noise scaling law for cellular representation learning.](https://doi.org/10.1038/s42256-026-01332-7)

- **期刊**：Nat Mach Intell (2026) | **命中方向**：`single-cell`
- **原文关键词 / MeSH**：Computational science, Machine learning, Scientific data
- **摘要**：Large genomic and imaging datasets can be used to train models that learn meaningful representations of cellular systems. Across domains, model performance improves predictably with dataset size and compute budget, providing a basis for allocating data and computation. Scientific data, however, are also limited by noise arising from factors such as molecular undersampling, sequencing errors and image resolution. Here we introduce mutual information with auxiliary signals as a metric of representation model performance and study its scaling with noise. By fitting more than 2,000 representation learning models across three data modalities (gene expression, sequence and image data), we show that noise defines a distinct axis along which performance improves. Noise scaling follows a logarithmic law. We derive the law from a model of noise propagation, and use it to define noise sensitivity and model capacity as benchmarking metrics. We show that protein-sequence representations tolerate error rates in modern sequencing data, whereas single-cell transcriptomic models remain noise limited at current measurement signal-to-noise ratio levels. Within transcriptomic cell-state representation learning models, we find that transformer-based models are more noise robust but less performant than variational autoencoders. Noise scaling metrics may support future model evaluation and experimental design.

### 3. [Extracting biological structure and heterogeneity from the nano to the macro scale.](https://doi.org/10.1038/s41592-026-03246-z)

- **期刊**：Nat Methods (2026 Dec 01) | **命中方向**：`General DL`
- **原文关键词 / MeSH**：None
- **摘要**：Fluorescence microscopy is an essential tool in biology. It has revealed great variability at multiple scales, in macromolecular complexes, cells and organisms. Understanding this variability will reveal the mechanisms by which genetically or biochemically identical systems adopt different biological states. Achieving this requires the ability to extract both the underlying biological structure and how it varies across the population. Currently, the field lacks general techniques to deal with arbitrary structures and different types of variability. Here we present SQUASSH, a convolutional neural network-based approach to freely fit structural models to fluorescence microscopy data that simultaneously quantifies variability to reveal correlations, dynamics and systematic distortions. SQUASSH is highly versatile: it accommodates diverse imaging modalities at length scales from nanometer to millimeter. This approach opens up applications such as revealing patterns in shape changes from the nano to the macro scale and characterizing systems biology of dynamical processes.

### 4. [IDPForge: deep learning of proteins with global and local regions of disorder.](https://doi.org/10.1038/s41467-026-79191-4)

- **期刊**：Nat Commun (2026 Oct 30) | **命中方向**：`General DL`
- **原文关键词 / MeSH**：Deep Learning, Intrinsically Disordered Proteins, Protein Conformation, Protein Folding, Scattering, Small Angle, Models, Molecular, X-Ray Diffraction, Algorithms, Software
- **摘要**：Although machine learning has transformed protein structure prediction of folded protein ground states with remarkable accuracy, intrinsically disordered proteins and regions (IDPs/IDRs) are defined by diverse and dynamical structural ensembles that are predicted with low confidence by algorithms such as AlphaFold and RoseTTAFold. We present a machine learning method, IDPForge (Intrinsically Disordered Protein, FOlded and disordered Region GEnerator), that exploits a transformer protein language diffusion model to create all-atom IDP ensembles and IDR ensembles that maintains the folded domains. IDPForge does not require sequence-specific training, back transformations from coarse-grained representations, nor ensemble reweighting. The created IDP/IDR conformational ensembles show good agreement with both NMR and SAXS solution experimental data, and options for biasing with experimental restraints are available if desired. IDPForge with these diverse capabilities facilitates integrative and structural studies for proteins that contain intrinsic disorder, and is available as an open source resource for general use.

### 5. [Deep learning-based analysis of routine histopathology slides predicts response to PARP inhibitors in high grade serous ovarian cancer.](https://doi.org/10.1038/s41467-026-79239-5)

- **期刊**：Nat Commun (2026 Nov 30) | **命中方向**：`General DL`
- **原文关键词 / MeSH**：Female, Humans, Poly(ADP-ribose) Polymerase Inhibitors, Ovarian Neoplasms, Deep Learning, Indazoles, Piperidines, Cystadenocarcinoma, Serous, Taxoids, Predictive Learning Models, Neoplasm Grading
- **摘要**：PARP inhibitors (PARPi) have transformed the treatment of high-grade serous tubo-ovarian cancer (HGSOC), but current predictive biomarkers lack accuracy, scalability, and availability. Here, we present an AI framework that infers PARPi response directly from routine hematoxylin and eosin (H&E)-stained slides. Given the limited availability of large PARPi-treated datasets, we use platinum-taxane chemotherapy response as a surrogate endpoint, training on 519 platinum-taxane-treated patients and validating in two independent cohorts comprising 3,905 patients. Across these cohorts, the model stratifies patients into risk groups based on overall survival, despite the variabilities across centers. Applied to an independent cohort of 118 BRCA-wildtype patients receiving first-line niraparib, the model's risk predictions are associated with progression-free and overall survival, independent of clinical covariates. To our knowledge, this is the first demonstration that PARPi response in HGSOC can be derived directly from routinely collected H&E slides, supporting more precise and accessible patient selection for PARPi therapy.

### 6. [Accelerating inverse materials design using generative diffusion models with reinforcement learning.](https://doi.org/10.1038/s42256-026-01334-5)

- **期刊**：Nat Mach Intell (2026) | **命中方向**：`General DL`
- **原文关键词 / MeSH**：Materials chemistry, Theory and computation
- **摘要**：Diffusion models promise to accelerate materials design by directly generating novel structures with desired properties, but existing approaches such as conditional generation typically require expensive and substantial labelled data (&gt;10,000) and lack adaptability. Here we present MatInvent, a general and efficient reinforcement learning workflow that optimizes diffusion models for goal-directed crystal generation. By formulating equivariant denoising as a multistep decision-making problem, MatInvent leverages policy gradient with reward-weighted Kullback-Leibler regularization, including experience replay and diversity filters to enhance optimization efficiency and sample diversity. For single-objective designs, MatInvent rapidly converges to target values within 60 iterations (~1,000 property evaluations) across electronic, magnetic, mechanical, thermal and physicochemical properties. Furthermore, MatInvent achieves robust optimization in design tasks with multiple conflicting properties, successfully proposing low-supply-chain-risk magnets and high-κ dielectrics. Compared with state-of-the-art methods, MatInvent exhibits comparable or superior generation performance under specified property constraints while markedly reducing the demand for property computation. Compatible with diverse diffusion model architectures and property constraints, MatInvent could offer broad applicability in materials discovery.

### 7. [Generating proteins with computationally predicted functions and multiple states via multimodal diffusion.](https://doi.org/10.1038/s42256-026-01329-2)

- **期刊**：Nat Mach Intell (2026) | **命中方向**：`General DL`
- **原文关键词 / MeSH**：Machine learning, Protein design
- **摘要**：Generating proteins with the full diversity and complexity of functions found in nature is a grand challenge in protein design. Here we present protein diffusion transformer (ProDiT), a multimodal diffusion model that unifies sequence and structure modelling paradigms to enable the generation of proteins with computationally predicted functions at scale. Trained on sequences, three-dimensional structures and annotations for 128 million proteins across the evolutionary landscape, ProDiT generates diverse, novel proteins that are computationally predicted to preserve known active- and binding-site motifs and can be conditioned on a wide range of molecular functions, spanning 463 Gene Ontology terms. We introduce a diffusion sampling protocol to design proteins with multiple functional states, and illustrate this protocol by computationally scaffolding enzymatic active sites from carbonic anhydrase and lysozyme such that they are predicted to be deactivated by a calcium effector. Our results showcase the capacity of ProDiT to satisfy design specifications inaccessible to existing generative models, thereby expanding the protein design toolkit.
