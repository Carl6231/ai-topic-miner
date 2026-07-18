# 儿童感染性死亡 × WASH/家庭能源轨迹错配：官方数据源核验

核验日期：2026-07-18（Asia/Shanghai）

拟议题目：**WASH 与家庭能源服务轨迹错配下的可预防儿童感染性死亡：2000–2021 年跨国筛查研究**

## 结论先行

结论为 **FEASIBLE_WITH_COVERAGE_AND_LICENSING_GATES**。

- WHO GHE 2021 的官方公共 OData 表 `GHE_FULL` 确实提供 2000–2021 **逐年**、183 个纳入国家、年龄、性别、死因分层的数据；腹泻、疟疾和下呼吸道感染的 GHE 代码已在实时数据中核实为 `110`、`220`、`390`。
- `GHE_FULL` 没有单独的 under-5 年龄代码。under-5 必须由 `Y0T1`（Under 1 year）和 `Y1T4`（1 to 4 years）相加构造；`TOTAL`、`FEMALE`、`MALE` 三种性别均可用。
- WHO 网页上的静态国家 XLSX **不是逐年面板下载**：只列 2000、2010、2015、2019、2020、2021 六个年份，且死亡数单位是千人。逐年 2000–2021 主分析应使用页面内嵌的 WHO XMart OData，而不是把六个 XLSX 误称为年度序列。
- OData 同时提供死亡数、死亡率（每 10 万相应年龄人口）和不确定区间字段。跨国筛查宜以重算的 under-5 cause-specific rate 为主、死亡数为辅。
- WDI 中清洁烹饪、电力、卫生支出、生育率覆盖较好；**安全管理饮水、卫生设施和女性教育是样本瓶颈**。在 183 个 GHE 国家中，四个核心服务指标均至少有一条数据的交集只有 110 国，四项均完整覆盖 22 年的交集为 100 国；再要求卫生支出和生育率全 22 年后为 97 国。
- 不能把女性教育设为主分析完整面板的强制变量：直接的成年女性教育程度指标只有 8 个 GHE 国家完整 22 年；女性中学毛入学率也只有 17 个 GHE 国家完整 22 年。它应是窗口摘要、滞后协变量或子样本敏感性变量。
- **BLOCKER（公开再分发/商业复用）**：GHE 下载页给出推荐引用，但没有在数据集页面声明一个清晰的数据集专属 Creative Commons 许可证。WHO 通用网站条款支持署名后的研究/私人学习摘录，但商业使用或大篇幅再发布需要书面许可。许可澄清前，不应把完整 GHE 原始或派生明细数据提交到公共仓库。

## 1. WHO GHE 2021：入口、范围与维度

### 1.1 第一方入口

- [WHO Global Health Estimates 总入口](https://www.who.int/data/global-health-estimates/)
- [WHO GHE：Leading causes of death（数据下载、推荐引用、内嵌 OData 图表）](https://www.who.int/data/gho/data/themes/mortality-and-global-health-estimates/ghe-leading-causes-of-death)
- [WHO country-level causes of death 2000–2021 方法文件](https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_cod_methods.pdf)
- [WHO GHO OData 使用说明](https://www.who.int/data/gho/info/gho-odata-api)
- [WHO XMart GHE_FULL 实时表](https://xmart-api-public.who.int/DEX_CMS/GHE_FULL?$top=1)

WHO 总入口明确把本次发布描述为 2000–2021、国家/地区、年龄、性别、死因分层的可比时间序列。Leading-causes 下载页同时提醒：由于数据和方法改变，本次 2000–2021 估计**不能与此前发布的 WHO 估计直接比较**。因此不得把 GHE 2019 等旧版与 GHE 2021 拼接。

### 1.2 静态 XLSX 与年度 OData 的边界

Leading-causes 页面当前只公开六个国家级死亡数工作簿：

- [2000](https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2000.xlsx?sfvrsn=fad0cc1a_5)
- [2010](https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_age_sex_2010_new.xlsx?sfvrsn=7b8f1cd0_6)
- [2015](https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2015.xlsx?sfvrsn=ef03f276_5)
- [2019](https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2019.xlsx?sfvrsn=af73850f_5)
- [2020](https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2020.xlsx?sfvrsn=1658d249_5)
- [2021](https://cdn.who.int/media/docs/default-source/gho-documents/global-health-estimates/ghe2021_deaths_bycountry_2021.xlsx?sfvrsn=91763f5c_5)

对 2021 文件的实际结构核验显示：年龄工作表含 `All ages`、`0-4`、`5-14`、`15-29`、`30-49`、`50-59`、`60-69`、`70+`；人员分为 Persons/Males/Females；表题明确为 `Estimated Deaths ('000)`。这类 XLSX 适合六个锚点年份的人工复核，不应作为年度面板抓取源。

网页内嵌图表实际调用的是 `https://xmart-api-public.who.int/DEX_CMS/GHE_FULL`。其参考表实时返回：

- [年份 `REF_YEAR_COD`](https://xmart-api-public.who.int/DEX_CMS/REF_YEAR_COD?$orderby=SEQUENCE%20desc&$select=CODE,TITLE)：2000–2021 共 22 个逐年值；
- [性别 `REF_SEX_COD`](https://xmart-api-public.who.int/DEX_CMS/REF_SEX_COD?$orderby=SEQUENCE&$select=CODE,TITLE)：`TOTAL`、`FEMALE`、`MALE`；
- [年龄 `REF_AGE_COD`](https://xmart-api-public.who.int/DEX_CMS/REF_AGE_COD?$orderby=SEQUENCE&$select=CODE,TITLE)：儿童相关代码为 `Y0T1`（Under 1 year）和 `Y1T4`（1 to 4 years），没有 `0-4`/under-5 API 代码；
- [国家参考表](https://xmart-api-public.who.int/REFMART/REF_COUNTRY?$select=CODE_ISO_3,NAME_SHORT_EN,GEO_SMALL_POP_FLAG,WHO_LEGAL_STATUS&$filter=GEO_SMALL_POP_FLAG%20eq%20false%20and%20WHO_LEGAL_STATUS%20eq%20%27M%27&$top=1000)：网页筛选口径为 WHO Member State 且非 small-population flag。

WHO 方法文件说明，国家级估计覆盖 2021 年人口大于 90,000 的 183 个 WHO 会员国；11 个会员国被排除。实时 `GHE_FULL` 核验也得到 183 个国家代码。

### 1.3 目标死因、字段和单位

| 拟用结局 | GHE 代码 | API 官方标签 | 建议 |
|---|---:|---|---|
| 腹泻死亡 | `110` | `Diarrhoeal diseases` | 主结局，单独筛查 |
| 下呼吸道感染死亡 | `390` | `Lower respiratory infections` | 主结局；数据源没有 `acute` 一词，论文变量名应遵从官方标签 |
| 疟疾死亡 | `220` | `Malaria` | 可选、预设的疟疾相关国家/地区分支，不建议默认与前两项合成全球主结局 |

上述三个代码均通过 `GHE_FULL` 实时记录和 2021 XLSX 的 GHE code/label 交叉核验。`GHE_FULL` 的相关字段为：

- `VAL_DTHS_COUNT_NUMERIC`：死亡数点估计，单位为**人**；
- `VAL_DTHS_COUNT_LOW`、`VAL_DTHS_COUNT_HIGH`：年龄单元的死亡数不确定区间；
- `VAL_DTHS_RATE100K_NUMERIC`：每 100,000 名相应年龄人口的死亡率；
- `ATTR_POPULATION_NUMERIC`：相应年龄/性别人口；
- `DIM_COUNTRY_CODE`、`DIM_YEAR_CODE`、`DIM_AGEGROUP_CODE`、`DIM_SEX_CODE`、`DIM_GHECAUSE_CODE/TITLE`：分层键。

这与静态 XLSX 的 `Deaths ('000)` 单位不同，导入时必须保留来源和单位字段，不能直接拼接数值。

### 1.4 under-5 构造规则

主分析建议固定 `DIM_SEX_CODE='TOTAL'`，对每个国家－年份－死因：

```text
under5_deaths = deaths(Y0T1) + deaths(Y1T4)
under5_population = population(Y0T1) + population(Y1T4)
under5_death_rate_per_100k = under5_deaths / under5_population * 100000
```

不要简单平均两个年龄组的现成死亡率。也不要把此率标成“每千活产死亡率”；其分母是 under-5 年龄人口，不是活产数。

**unknown / interval caveat**：两个年龄单元的 lower/upper quantile 不能在没有联合不确定性信息时直接相加并宣称为 under-5 95% 区间。点估计死亡数可以相加；合成区间需 WHO 提供协方差/抽样结果或明确方法。六个静态 XLSX 的 `0-4` 工作表可用于点估计核对，但不解决年度联合区间问题。

### 1.5 可执行抓取与完整性门槛

推荐按年份请求，每年返回 `183 countries × 2 ages × 3 causes = 1,098` 行，避免依赖大查询分页：

```bash
curl --fail --get 'https://xmart-api-public.who.int/DEX_CMS/GHE_FULL' \
  --data-urlencode '$filter=DIM_YEAR_CODE eq 2021 and DIM_SEX_CODE eq '\''TOTAL'\'' and (DIM_AGEGROUP_CODE eq '\''Y0T1'\'' or DIM_AGEGROUP_CODE eq '\''Y1T4'\'') and (DIM_GHECAUSE_CODE eq 110 or DIM_GHECAUSE_CODE eq 220 or DIM_GHECAUSE_CODE eq 390)' \
  --data-urlencode '$select=DIM_COUNTRY_CODE,DIM_YEAR_CODE,DIM_AGEGROUP_CODE,DIM_SEX_CODE,DIM_GHECAUSE_CODE,DIM_GHECAUSE_TITLE,ATTR_POPULATION_NUMERIC,VAL_DTHS_COUNT_NUMERIC,VAL_DTHS_COUNT_LOW,VAL_DTHS_COUNT_HIGH,VAL_DTHS_RATE100K_NUMERIC' \
  --data-urlencode '$count=true' \
  --data-urlencode '$top=2000'
```

对 2000–2021 全部 22 年逐年执行后，预期核心单元数为 `24,156 = 183 × 22 × 2 × 3`。2026-07-18 的实时 `$count=true` 核验正好返回 24,156。抓取器应以以下条件作为硬门槛：

1. 每年 1,098 行且无重复五键；
2. 每个死因－年龄组合均有 183 个国家；
3. 所有 count、population 非负，population 大于 0；
4. 重算的年龄别率与 API 率在容许的舍入误差内一致；
5. 保存请求 URL、抓取时间、HTTP 状态、原始 JSON 哈希和 WHO 发布/方法版本；
6. 失败或少行必须记录为 `BLOCKER`/source failure，不能静默继续。

## 2. WDI 候选指标与实际端点核验

### 2.1 核验口径

World Bank 的 [Indicators API 官方文档](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api-documentation) 说明 V2 API 无需 API key；[Basic Call Structure](https://datahelpdesk.worldbank.org/knowledgebase/articles/898581-api-basic-call-structures) 支持 `country/all`、年份范围、JSON 和 `per_page`。

本表不是只查 metadata：每一项均实际请求了以下数据端点模板，并检查了非空 country-year 值：

```text
https://api.worldbank.org/v2/country/all/indicator/{CODE}?date=2000:2021&format=json&per_page=20000
```

覆盖统计快照日期为 2026-07-18。分母是 World Bank Country API 中 `region.id != 'NA'` 的 217 个非聚合 country/area 记录；它不是“217 个主权国家”。`完整22年` 指 2000–2021 每年均非空。

### 2.2 指标表

| 角色 | WDI 代码与官方定义 | 实际 `country/all` 数据端点 | 217 中有任意值 | 2000 | 2021 | 完整22年 | 决策 |
|---|---|---|---:|---:|---:|---:|---|
| 安全饮水 | [`SH.H2O.SMDW.ZS`](https://data.worldbank.org/indicator/SH.H2O.SMDW.ZS) People using safely managed drinking water services (% of population) | [JSON](https://api.worldbank.org/v2/country/all/indicator/SH.H2O.SMDW.ZS?date=2000%3A2021&format=json&per_page=20000) | 151 | 144 | 150 | 143 | 核心，但为主要缺失瓶颈；不应插补结构性全空国家 |
| 安全卫生设施 | [`SH.STA.SMSS.ZS`](https://data.worldbank.org/indicator/SH.STA.SMSS.ZS) People using safely managed sanitation services (% of population) | [JSON](https://api.worldbank.org/v2/country/all/indicator/SH.STA.SMSS.ZS?date=2000%3A2021&format=json&per_page=20000) | 146 | 137 | 144 | 135 | 核心，但为主要缺失瓶颈 |
| 清洁烹饪 | [`EG.CFT.ACCS.ZS`](https://data.worldbank.org/indicator/EG.CFT.ACCS.ZS) Access to clean fuels and technologies for cooking (% of population) | [JSON](https://api.worldbank.org/v2/country/all/indicator/EG.CFT.ACCS.ZS?date=2000%3A2021&format=json&per_page=20000) | 189 | 189 | 189 | 189 | 核心；定义按 WHO 指南排除 kerosene |
| 电力 | [`EG.ELC.ACCS.ZS`](https://data.worldbank.org/indicator/EG.ELC.ACCS.ZS) Access to electricity (% of population) | [JSON](https://api.worldbank.org/v2/country/all/indicator/EG.ELC.ACCS.ZS?date=2000%3A2021&format=json&per_page=20000) | 215 | 211 | 215 | 211 | 核心；覆盖最好 |
| 卫生支出占比 | [`SH.XPD.CHEX.GD.ZS`](https://data.worldbank.org/indicator/SH.XPD.CHEX.GD.ZS) Current health expenditure (% of GDP) | [JSON](https://api.worldbank.org/v2/country/all/indicator/SH.XPD.CHEX.GD.ZS?date=2000%3A2021&format=json&per_page=20000) | 193 | 184 | 193 | 184 | 推荐的卫生投入协变量；不是卫生服务可及性的直接测量 |
| 卫生支出资源量（备选） | [`SH.XPD.CHEX.PP.CD`](https://data.worldbank.org/indicator/SH.XPD.CHEX.PP.CD) Current health expenditure per capita, PPP (current international $) | [JSON](https://api.worldbank.org/v2/country/all/indicator/SH.XPD.CHEX.PP.CD?date=2000%3A2021&format=json&per_page=20000) | 193 | 184 | 193 | 184 | 用于敏感性；“current international $”的跨期解释需谨慎 |
| 成年女性教育程度（概念首选） | [`SE.SEC.CUAT.LO.FE.ZS`](https://data.worldbank.org/indicator/SE.SEC.CUAT.LO.FE.ZS) Educational attainment, at least completed lower secondary, population 25+, female (%) (cumulative) | [JSON](https://api.worldbank.org/v2/country/all/indicator/SE.SEC.CUAT.LO.FE.ZS?date=2000%3A2021&format=json&per_page=20000) | 193 | 30 | 81 | 8 | 极稀疏；仅作窗口摘要/子样本敏感性，不能要求完整年度轨迹 |
| 女性教育参与（轨迹代理） | [`SE.SEC.ENRR.FE`](https://data.worldbank.org/indicator/SE.SEC.ENRR.FE) School enrollment, secondary, female (% gross) | [JSON](https://api.worldbank.org/v2/country/all/indicator/SE.SEC.ENRR.FE?date=2000%3A2021&format=json&per_page=20000) | 202 | 110 | 148 | 18 | 比 attainment 稠密，但不是成年女性已受教育程度；若用于儿童死亡，应预设滞后并明确代理变量边界 |
| 生育率 | [`SP.DYN.TFRT.IN`](https://data.worldbank.org/indicator/SP.DYN.TFRT.IN) Fertility rate, total (births per woman) | [JSON](https://api.worldbank.org/v2/country/all/indicator/SP.DYN.TFRT.IN?date=2000%3A2021&format=json&per_page=20000) | 217 | 217 | 217 | 217 | 推荐协变量；完整覆盖 |

### 2.3 与 GHE 183 国的交集和明显缺失

将 WDI ISO3 与 GHE 183 国相交后：

| 指标 | GHE 183 中有任意值 | GHE 183 中完整22年 | GHE 183 中 2000 | GHE 183 中 2021 |
|---|---:|---:|---:|---:|
| 安全饮水 | 130 | 124 | 125 | 129 |
| 安全卫生设施 | 132 | 123 | 125 | 130 |
| 清洁烹饪 | 180 | 180 | 180 | 180 |
| 电力 | 183 | 179 | 179 | 183 |
| 卫生支出占 GDP | 182 | 174 | 174 | 182 |
| 成年女性 lower-secondary attainment | 175 | 8 | 25 | 80 |
| 女性中学毛入学率 | 180 | 17 | 98 | 132 |
| 生育率 | 183 | 183 | 183 | 183 |

明显缺失示例（不是完整清单）：安全饮水在整个 2000–2021 窗口对 Angola、Burundi、Burkina Faso、Cameroon、Eritrea、Somalia、South Sudan、Sudan、Yemen、Zambia 等 GHE 国家全空；安全卫生设施也对 51 个 GHE 国家全空。直接成年女性教育程度在 2021 年对 103/183 个 GHE 国家没有值。

交集门槛：

- WASH 两项 + 清洁烹饪 + 电力均“至少有一值”：110 国；四项均完整 22 年：100 国。
- 再要求卫生支出和生育率完整 22 年：97 国。
- 再强制成年女性 attainment 完整 22 年：5 国；改用女性中学毛入学率也只有 7 国。

因此主分析不应要求全部协变量构成一个严格平衡面板。建议先锁定 GHE 183 的结局母集，按指标报告可用样本和缺失机制；核心轨迹可使用预设端点窗口/最小有效年份门槛，女性教育放在滞后窗口摘要或敏感性子样本。安全管理服务缺失时，可预设 `at least basic` WASH 指标作为**敏感性分析**，但不得无声明地替代“safely managed”暴露。

## 3. 许可、引用与可复现性

### 3.1 WHO GHE

Leading-causes 页面给出的推荐引用是：

> Global Health Estimates 2021: Deaths by Cause, Age, Sex, by Country and by Region, 2000-2021. Geneva, World Health Organization; 2024.

论文和数据清单还应引用 GHE 页面、country-level causes 方法文件、具体 OData 表 URL 和访问日期。

[WHO 通用网站条款](https://www.who.int/about/policies/terms-of-use) 允许为研究或私人学习审阅、复制或翻译网页信息摘录，但要求确认 WHO 为来源并给出 URL；出售、商业用途、大篇幅复制/翻译或其他用途需要事先书面授权。[WHO Copyright, Licensing and Permissions](https://www.who.int/about/policies/publishing/copyright) 也要求以具体作品的版权声明为准。

**BLOCKER**：GHE 数据下载页和 XLSX Notes 工作表未显示明确的数据集专属 CC 许可证。因此：

- 本地、非商业研究抓取和分析可按通用条款署名并记录 URL；
- 许可澄清前，仓库只提交抓取代码、URL manifest、哈希和聚合结果，不提交完整原始/行级 GHE 数据；
- 若计划公开发布可重建的国家－年份－年龄－死因明细、商业使用或大规模再分发，应向 WHO 数据页面联系人/permissions 渠道确认授权。

### 3.2 World Bank WDI

[World Bank Data Access and Licensing](https://datacatalog.worldbank.org/public-licenses) 说明 World Bank 自产并作为开放数据分发的数据集默认采用 CC BY 4.0（除非另有标注），要求适当署名并说明改动；各候选指标的官方 Data 页面当前也显示 `License: CC BY-4.0`。仍应保留每个指标页面列出的上游机构（如 WHO/UNICEF JMP、WHO、UNESCO UIS、SDG 7 partners）和访问日期。

clean-cooking 页面同时在上游来源 note 中出现 `CC BY-NC 3.0 IGO`，而页面的指标级 license 显示 `CC BY-4.0`。这对本项目的非商业研究不构成运行阻塞，但若要商业再分发，应把该不一致视为 **unknown** 并向 World Bank/上游提供者确认，而不是自行选择更宽松许可。

## 4. 最小可执行研究设计建议

1. **结局分开做**：腹泻和下呼吸道感染各自为主筛查；疟疾作为预设可选分支。可以有“选定感染性死因合计”次要结局，但不能把它称为全部可预防感染性死亡。
2. **率为主、数为辅**：主指标为 under-5 cause-specific deaths per 100,000 under-5 population；死亡数用于绝对负担排序。保留原始两个年龄单元并在分析层构造 under-5。
3. **双重缺口分别保留**：WASH 轴至少保留安全饮水和安全卫生设施；家庭能源轴保留清洁烹饪和电力，不先合成一个不可审计的综合指数。
4. **缺失先于建模**：先输出国家×指标覆盖矩阵、端点可用年份和被排除原因；不得用线性插值制造安全管理 WASH 或女性教育的完整轨迹。
5. **女性教育降级为敏感性协变量**：概念上首选成年女性 lower-secondary attainment；需要轨迹时可用 female secondary enrollment，但必须标成参与度代理并预设滞后。
6. **只做描述性错配筛查**：报告哪些国家的死亡率下降与服务改善同步/不同步；不用“导致”“政策成功”“可归因死亡”或 PAF 语言。
7. **冻结来源版本**：保存每次 WHO/WDI 请求、访问时间、响应哈希、行数、字段字典和许可快照；WDI/WHO 均可能修订历史值。

## 5. 上线前硬门槛

- `PASS_GHE_ANNUAL_CORE`：24,156 个 WHO 核心单元完整且键唯一；
- `PASS_UNDER5_RECONCILIATION`：六个锚点年份中，API 两年龄组点估计之和与 XLSX `0-4` 点估计在舍入范围内一致；
- `PASS_WDI_ENDPOINTS`：所有使用的代码必须由真实 `country/all` 数据端点返回非空值，不能只通过 metadata；
- `PASS_COVERAGE_REPORT`：每个分析结果同时给出请求窗口、实际可用窗口、国家数和排除原因；
- `BLOCKER_GHE_REDISTRIBUTION_LICENSE`：在数据集专属许可未确认前，不公开再分发完整 GHE 行级数据；
- `BLOCKER_FEMALE_EDUCATION_BALANCED_PANEL`：不得把女性教育设为全样本完整年度面板的必需变量。
