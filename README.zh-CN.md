# MeasureDiff

[English](README.md)

用于比较两个**科学测量数据导出版本**的轻量离线 CLI。它区分三个问题：物理量是否发生变化？原始数值文本或单位是否改变？记录的来源引用是否改变？

例如，1 s → 1000 ms 的物理量相同，但表示方式不同；如果原始文件引用也变化，则单独报告。复合标识符按原样匹配（`007` ≠ `7`），重复键直接拒绝，不按顺序随意匹配。

## 安装

Python 3.10+，无运行时依赖。

```bash
python -m pip install .
```

## 使用

内置的合成示例覆盖单位转换、真实数值变化、空值与零、仅来源变化，以及新增和删除记录。

```bash
measurediff examples/before.csv examples/after.csv --key sample --key metric --value value --unit unit --source source
```

机器可读的复核报告包含原始单元格、CSV 物理行范围、精确归一化物理量及双侧文件 SHA-256：

```bash
measurediff examples/before.csv examples/after.csv --key sample --key metric --value value --unit unit --source source --format json
```

两个例子均故意包含差异（退出码 1）。

| 示例 | 物理量 | 表示方式 | 记录来源 |
|---|---|---|---|
| 1 s → 1000 ms | 相等 | 数值和单位文本变化 | 变化 |
| 1 s → 1001 ms | 变化 | 数值和单位文本变化 | 相同 |
| 空值 → 0 mL | 缺失性变化 | 数值变化 | 相同 |
| 0 mg → 00 mg | 相等 | 数值文本变化 | 相同 |
| 1000 ms → 1000 ms | 相等 | 相同 | 变化 |

## 机器人时间戳示例

[合成机器人 CSV 快照](examples/robotics/) 展示如何比较归一化的事件日志，而非原始机器人记录。每个测量值使用稳定的 `event_id` 和 `metric` 标识：B 与 C 故意具有相同的日志时间戳，因此不能把时间戳或行序作为事件标识。整数纳秒转为精确十进制秒（`s`）文本，不经过浮点数转换。

```bash
measurediff examples/robotics/before.csv examples/robotics/repacked.csv --key event_id --key metric --value value --unit unit --source source
measurediff examples/robotics/repacked.csv examples/robotics/shifted.csv --key event_id --key metric --value value --unit unit --source source
measurediff examples/robotics/repacked.csv examples/robotics/duplicate.csv --key event_id --key metric --value value --unit unit --source source
```

- 重新打包并调整行序：六项测量的物理量和文本均相同，但记录来源引用全部变化（退出码 1）。
- 一纳秒偏移：即使纪元时间很大，也能精确定位到 B 的日志时间变化；来源引用不变（退出码 1）。
- 重复事件与指标组合键：因身份歧义而拒绝输入，不生成报告（退出码 2）。

此示例假设外部导出过程已保留稳定事件标识、时钟含义及所属时钟域。MeasureDiff 不解析 MCAP，不验证时钟同步、来源真实性或机器人的实际物理行为。

## 测量回归门禁与审核报告（0.2.0）

可选容差策略区分*记录发生变化*与*CI 回归*。合成示例中，时长增加 1 毫秒、质量增加 1% 均符合显式阈值，因此第一条命令返回 0，报告仍保留精确差异。第二条命令中的时长增加 2 毫秒，超过预算，返回 1。

```bash
measurediff examples/policy-before.csv examples/policy-after.csv --key sample --key metric --value value --unit unit --source source --policy examples/policy.json --format json
measurediff examples/policy-before.csv examples/policy-regression.csv --key sample --key metric --value value --unit unit --source source --policy examples/policy.json --format html > regression.html
```

在本机打开独立 HTML，按差异维度筛选、搜索键、分页查看各记录并检查原始单元格与精确换算证据。无需外部服务。报告包含原始值、来源引用及标识，请妥善保管。

[策略 JSON](examples/policy.json) 遵循以下约定：

- 必须有 `schema_version: 1`、`rules`（最多 512 条）、`fail_on`；拒绝未知、重复字段及选择器重叠（策略最大 1 MiB）。
- 每条规则包括唯一 `name`、`match`（声明的键列及非空精确字符串值）、现有单位表中的 `unit`，以及非负十进制**字符串**形式的 `absolute` 和 `relative`。空匹配适用于全部键；规则在所有可能键上不得重叠。无匹配规则时使用精确比较。
- 已知且量纲相容的物理量在满足 `abs(after - before) <= max(absolute, relative * abs(before))` 时通过，绝对容差先换算为基准单位。相对容差是无量纲比例（如 `"0.01"` 为 1%），以**比较前**的值为基准，不是对称比较。基准为零时仅绝对容差起作用。全程精确有理数计算。JSON v2 将策略 SHA-256、规则、差值、阈值和原因码与原精确维度独立记录。
- 新增/删除键、缺失状态改变、超阈值差异一定违反策略。非法或不可比测量、规则量纲不匹配均不能判定通过。可选 `fail_on` 项：`representation`（表示变化）、`recorded_source`（记录来源变化）、`unknown_source`（来源未知）。来源策略需要指定 `--source`，且只检查匹配记录。
- 使用 `--policy` 时，退出码 **0** 表示无策略违反（仍可能存在精确差异），**1** 表示违反策略，**2** 表示输入无效或测量/规则不可比，优先于 1。未指定时保留 v1 报告及原退出码。API：`compare(..., policy=Path("examples/policy.json"))`。

容差是软件审核预算，不能证明科学等效、不确定度、统计显著性或仪器准确度。

## 多候选版本回归工作台（0.3.0）

将多份独立导出的候选版本与**同一份仅读取一次的基线及容差策略**比较。这是批量回归门禁，不是生物学重复样本的统计分析。使用内置合成示例：

```bash
measurediff-suite examples/policy-before.csv --candidate release-ok=examples/policy-after.csv --candidate release-regression=examples/policy-regression.csv --key sample --key metric --value value --unit unit --source source --policy examples/policy.json --format html > suite.html
```

在本地打开 `suite.html`：一个候选版本通过容差门禁，另一版本违反阈值，整体退出码为 **1**。支持候选状态筛选、基线覆盖率搜索、分页证据和按键下钻，定位具体回归。省略 `--policy` 则执行精确比较；`--format json` 输出完整机器可读报告。

- 候选格式为 `LABEL=CSV`，标签唯一，保留输入顺序。每个候选独立使用相同基线字节和策略，与其他候选无关。
- 每个基线键统计预期候选数、键存在/缺失、候选输入错误、物理量已知且可比较、两侧测量缺失、缺失状态改变、不可比和违规。不同统计可重叠（例如物理量可比较但违反策略量纲）。输入错误保留在总数中，既不计为存在也不计为缺失。新增键收录在各候选的完整报告。
- 每个基线键的最差预算使用量为跨候选比较精确有理数 `delta / positive_limit`，不跨量纲比较绝对差值。零预算且差值非零的违规另计，不除以零。未启用策略时不计算预算使用量。
- 退出码 **2** 优先于 **1**，再优先于 **0**。基线/策略非法或超出工作台限制时不输出报告，返回 2；候选文件非法或不可读时保留明确错误条目、不生成该候选的计算报告，继续审核其他候选，但整体返回 2。合法输入中的不可比测量仍保留完整单候选报告，通过的候选不能抵消其他失败。
- 限制：最多 32 个带标签候选，每份 CSV 8 MiB，最多 100,000 条详细记录（同时限制基线键与候选组合数），序列化报告或转义后 HTML 数据 64 MiB。报告包含完整私有数据。原双文件命令行及 v1/v2 行为不变。
- Python API：`from measurediff.suite import compare_suite`，再调用 `compare_suite(baseline, [("name", candidate)], keys=[...], value=..., unit=..., policy=...)`。

## 比较宽表与长表测量导出

实验室软件与仪器经常以不同表格布局导出相同观测。无需人工在电子表格中
重排数据，独立的布局清单明确指定原始列如何映射到统一主键、指标、数值、
单位与记录的来源引用。不会改动原始导出文件。相关宽表、长表转换概念可参见
[pandas 数据重排说明](https://pandas.pydata.org/docs/user_guide/reshaping.html)，
MeasureDiff 本身不需要 pandas。

```bash
measurediff-layout examples/layout/before.csv examples/layout/after.csv \
  --before-map examples/layout/before-map.json --after-map examples/layout/after-map.json \
  --policy examples/layout/policy.json --format html > layout.html
```

本地打开独立 HTML。合成 before 文件中每行有两项测量，after 文件每项
测量独占一行，单位、记录顺序、列名和指标名称均有变化。原始编号
`007` 与 `7` 不会被合并。四条测量记录采用统一复合身份
`(run, sample, metric)`（别名排序后追加保留的 metric 主键）。

| 样本 / 指标 | Before → after | 含义 |
| --- | --- | --- |
| 007 / duration | 1000 ms → 1 s | 物理量相等；表示和记录的来源发生变化。 |
| 007 / mass | 1000 mg → 1.005 g | 增加 5 mg，在配置的 10 mg 绝对容差范围内。 |
| 7 / duration | 1000 ms → 1.002 s | 增加 2 ms，超出配置的 1 ms 绝对容差。 |
| 7 / mass | 2000 mg → 2 g | 物理量相等，表示发生变化。 |

采用该策略时，示例预期退出码为 **1**。省略策略可执行精确比较，
选择 JSON 格式可获取完整的 schema v3 报告。

- 清单使用 `schema_version: 1`、`layout: "wide" | "long"`、
  `keys`（统一主键名称映射到原始列名）、`ignore`（明确排除列）
  及 `measurements`。原始的每一列都须声明或明确忽略，不自动推断映射。
- 宽表每种指标配置一个描述：`metric`（统一指标名称）、`value`
  （原始值列）、`unit`（`{"constant":"ms"}` 或 `{"column":"Units"}`）
  和 `source`（列对象或 null）。长表使用单个描述，其中 `metric_column`
  指定指标列，`metric_aliases` 指定原名称到统一名称的映射或 null，
  其他值、单位和来源字段一致。参见 [examples/layout](examples/layout/) 中的实际清单。
- 复合身份精确比较字符串，不隐式去空格、转类型或按行序配对；
  统一主键重复视为输入错误，即使原因是两个别名映射到同一指标。
  空值仍为缺失而非零值；延用已有兼容单位及容差策略约定。
- 映射报告保留原文件及清单 SHA-256、原始列名、行跨度、指标别名或常量
  的声明来源和值/单位/来源单元格证据。清单指定的单位常量不冒充原始单元格
  中读取的单位。记录的来源引用也并不能证明原始数据真实性。
- 限制：每个 CSV 8 MiB、每份清单 1 MiB，最多 32 个主键别名、512 个宽表指标、
  每份输入展开后 100,000 项测量及总计 100,000 个不同的比较主键；报告上限 64 MiB。
  输入/映射无效或物理量不可比较，退出码为 **2**；映射无效不生成计算报告。
  不使用策略时，退出码 1 表示精确比较存在可报告差异；使用策略则表示违规。
  布局映射和容差不能证明科学等效性。报告可能含私有样本标识和来源引用，
  分享前应检查。Shell 重定向会覆盖原有文件，请选择新输出路径。

## 数据约定和限制

- 长表 CSV，UTF-8（接受 BOM），列名精确匹配；重复传入 `--key` 指定复合键。拒绝空键、重复键、重复表头、必需列缺失、CSV 语法异常或字段数量异常。不按行序配对、不修剪键或改变大小写，不将键转为数字。
- 每个文件只读取一次；只读，无网络请求。JSON 按稳定排序列出匹配、新增和删除的全部键，保留原始单元格及实际物理起止行。
- 仅支持有限大小写敏感单位：时间（s、ms、us、µs）、长度（m、cm、mm、um、µm）、质量（kg、g、mg、ug、µg、ng）、体积（L、mL、uL、µL、nL）、摩尔浓度（M、mM、uM、µM、nM）。不声称 UCUM 兼容，不推断单位、不支持仿射或对数单位、不跨量纲转换。JSON 用整数字符串系数 × 10^指数 表示基准单位下的已知量；不受 Decimal 精度上下文舍入影响。
- 空值表示缺失而不是零。缺失值不转换。非空非法数值或未知单位标记为无效，量纲不相容的匹配项不会判为相等。数值需为 ASCII 十进制或科学计数法（≤256 字符，解析指数绝对值 ≤1000）。
- 记录的来源引用仅按字符串比较。一侧缺少指定来源列或来源为空时结果为 unknown。引用一致并不能证明来源真实或内容一致。输入文件 SHA-256 仅对应实际导出字节，不证明科学有效性。
- 仅比较声明的列。两个版本的同一键必须对应相同测量语义及条件；工具无法证明这一点。将相关条件编码到键或独立验证后再解释差异。本工具不验证实验流程、测量不确定度、仪器准确性或隐私。
- 默认退出码（未指定策略）：**0** 无可报告差异，且没有不可比较的测量值；**1** 有可报告差异，但没有不可比较的测量值；**2** 输入无效或存在不可比较的测量值（优先于 1）。输入无效时在 stderr 输出错误，不生成报告；存在不可比较的测量值时仍会生成报告。仅记录的来源未知不算差异，但 JSON 会记录。文本模式输出汇总及变化/不可比较项，JSON 包含所有记录。

相关项目：[daff](https://github.com/paulfitz/daff) 比较带键表格；[Consilience](https://pypi.org/project/consilience/) 考察带单位与条件的测量一致性。MeasureDiff 专注于小型**版本差异审核**，将精确物理量、表示及记录来源分开呈现，不声称替代上述项目或首创单位比较。

## 测试

```bash
python -m unittest discover -s tests -v
```

示例均为合成数据。初版采用 AI 辅助开发，并经检查和测试。MIT 许可证。
