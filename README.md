# 魏晋南北朝历史搜索 Skill

用于执行中国魏晋南北朝（约 220-589）研究的结构化工作流。

该 Skill 的目标是：
- 用可核验证据构建历史结论，而不是凭叙事补空。
- 统一时间、地名、人物关系口径，减少错配和幻觉。
- 输出可复用的速查表，支持专题持续迭代。

## 适用场景

当用户提到以下主题时应优先触发：
- 魏晋、三国至隋前、南北朝
- 西晋末年、八王之乱、永嘉之乱
- 门阀士族、九品中正、北魏汉化、淝水之战、侯景之乱
- 人物关系、政权沿革、史料互证、时间线、历史速查表、PEST 分析

## 核心能力

- 历史学研究强制流程（问题界定 -> 术语标准化 -> 证据分级 -> 事实卡片 -> 交叉核验 -> 输出速查）
- 防幻觉硬约束（禁止编造年号/人物/战役，禁止将 C 级资料升格为结论）
- 西晋末年专项分析框架（290-317 的阶段切分、因果链、三层解释）
- 质量差评触发的自我强化闭环（4 向诊断 -> 尖锐自评 -> 用户确认 -> 实际修改）

## 目录结构

```text
wei-jin-nan-bei-chao-historical-research/
├── SKILL.md
├── README.md
├── references/
│   ├── base-chronology-and-world-index.md
│   └── output-templates.md
└── scripts/
    ├── cbdb_lookup.py
    └── wiki_lookup.py
```

## 关键文件说明

- SKILL.md
  - 主技能定义与执行规则。
  - 包含触发描述、强制流程、输出结构、防幻觉约束。

- references/base-chronology-and-world-index.md
  - 魏晋南北朝基础锚点时间线。
  - 同期世界历史索引。
  - 泰始律专题速查内容。

- references/output-templates.md
  - 时间轴、事件、人物、关系、年号、争议点、PEST 的模板集合。

- scripts/cbdb_lookup.py
  - 面向 CBDB 的人物结构化查询脚本。
  - 可按姓名或 CBDB ID 查询，输出 Markdown 摘要与链接。

- scripts/wiki_lookup.py
  - 在基础事实不足时使用的 Wikipedia 补充脚本。
  - 中文优先，英文回退；结果自动标记为 C 级参考。

## 快速开始

### 1) 人物查询（CBDB）

```bash
python scripts/cbdb_lookup.py 谢安 谢安石
python scripts/cbdb_lookup.py --id 21246
```

### 2) 基础背景补充（Wikipedia）

```bash
python scripts/wiki_lookup.py 泰始律
python scripts/wiki_lookup.py 谢安 东晋
python scripts/wiki_lookup.py "五服制罪"
```

## 推荐输出规范

默认至少输出 4 张速查表：
- 时间轴表
- 事件速查表
- 人物速查表
- 关系类表（人物关系或政权关系）

并附：
- 争议点与证据缺口
- 下一步研究路径（关键词 + 史料建议）

## 证据分级约定

- A 级：核心史籍原文、编年材料、可核验一手资料
- B 级：高质量学术专著、论文、权威教材
- C 级：百科与概述材料（仅作背景线索）

结论优先使用 A+B；仅有 C 级时，必须显式标注待核验。

## 已知边界

- 本 Skill 提供的是研究框架与核验流程，不替代史学原典细读。
- 脚本输出仅用于加速信息汇总，不能绕过证据分级和交叉核验。

## 贡献建议

欢迎以 Pull Request 方式贡献：
- 扩充 references 的专题模板与关键词索引
- 提升 scripts 的鲁棒性与错误提示
- 增加针对特定专题（法制、军事地理、宗教传播）的可复用表格

提交前建议自检：
- 结论是否可回溯到证据条目
- 时间、人名、地名是否一致
- C 级内容是否被错误当作定论

## License

本目录默认遵循仓库整体 License 与贡献规范。
若无单独声明，请以仓库根目录的 License 文件为准。
