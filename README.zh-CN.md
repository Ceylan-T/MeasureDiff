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

## 数据约定和限制

- 长表 CSV，UTF-8（接受 BOM），列名精确匹配；重复传入 `--key` 指定复合键。拒绝空键、重复键、重复表头、必需列缺失、CSV 语法异常或字段数量异常。不按行序配对、不修剪键或改变大小写，不将键转为数字。
- 每个文件只读取一次；只读，无网络请求。JSON 按稳定排序列出匹配、新增和删除的全部键，保留原始单元格及实际物理起止行。
- 仅支持有限大小写敏感单位：时间（s、ms、us、µs）、长度（m、cm、mm、um、µm）、质量（kg、g、mg、ug、µg、ng）、体积（L、mL、uL、µL、nL）、摩尔浓度（M、mM、uM、µM、nM）。不声称 UCUM 兼容，不推断单位、不支持容差、仿射或对数单位、不跨量纲转换。JSON 用整数字符串系数 × 10^指数 表示基准单位下的已知量；不受 Decimal 精度上下文舍入影响。
- 空值表示缺失而不是零。缺失值不转换。非空非法数值或未知单位标记为无效，量纲不相容的匹配项不会判为相等。数值需为 ASCII 十进制或科学计数法（≤256 字符，解析指数绝对值 ≤1000）。
- 记录的来源引用仅按字符串比较。一侧缺少指定来源列或来源为空时结果为 unknown。引用一致并不能证明来源真实或内容一致。输入文件 SHA-256 仅对应实际导出字节，不证明科学有效性。
- 仅比较声明的列。两个版本的同一键必须对应相同测量语义及条件；工具无法证明这一点。将相关条件编码到键或独立验证后再解释差异。本工具不验证实验流程、测量不确定度、仪器准确性或隐私。
- 退出码：**0** 无可报告差异，且没有不可比较的测量值；**1** 有可报告差异，但没有不可比较的测量值；**2** 输入无效或存在不可比较的测量值（优先于 1）。输入无效时在 stderr 输出错误，不生成报告；存在不可比较的测量值时仍会生成报告。仅记录的来源未知不算差异，但 JSON 会记录。文本模式输出汇总及变化/不可比较项，JSON 包含所有记录。

相关项目：[daff](https://github.com/paulfitz/daff) 比较带键表格；[Consilience](https://pypi.org/project/consilience/) 考察带单位与条件的测量一致性。MeasureDiff 专注于小型**版本差异审核**，将精确物理量、表示及记录来源分开呈现，不声称替代上述项目或首创单位比较。

## 测试

```bash
python -m unittest discover -s tests -v
```

示例均为合成数据。初版采用 AI 辅助开发，并经检查和测试。MIT 许可证。
