# PaperLab 论文工作台

把 Origin 的出版级成图与 SPSS 的统计过程收进一个本地程序，共用一套列元数据，离线可用。

> 壳统一界面，元数据统一语义，内置引擎保底，Origin 与 SPSS 当可选增强。

## 运行

```powershell
# 环境已建在 .venv（Python 3.14.5），依赖见 requirements.txt
.\run_paperlab.bat
# 或
.venv\Scripts\python.exe -m paperlab
```

国内网络安装依赖建议走镜像：

```powershell
.venv\Scripts\python.exe -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
```

## 验证

```powershell
.venv\Scripts\python.exe -m unittest discover -s paperlab.tests -p "test_*.py"   # 单元测试
.venv\Scripts\python.exe -m paperlab.tests.smoke_pipeline                       # 最小链路
.venv\Scripts\python.exe -m paperlab.tests.perf_100k                            # 10 万行性能
.venv\Scripts\python.exe -m paperlab.tests.integration_demo                     # 端到端，产物在 samples/
```

## P0 范围（开发以此为准，不擅自扩张）

**8 个图型**：散点、线+符号、线、柱状（分组/堆叠）、误差棒、箱线、直方、双 Y。

**9 个统计过程**：描述统计、频数、交叉表+卡方、单样本 t、独立样本 t（含 Levene/Welch）、
配对 t、单因素 ANOVA + 事后（LSD/Tukey）、相关（Pearson/Spearman/Kendall）、线性回归（OLS）。

## 架构要点

- `core/`：`ColumnMeta`（Origin 列属性与 SPSS 变量视图的统合点）、`Dataset`、`.pflab` 工程（zip + parquet）、30 秒自动保存。
- `io/`：csv/txt 编码与分隔符探测、xlsx、dta、parquet；`sav.py` 经 pyreadstat 保留值标签/变量标签/缺失值。
- `plot/`：`Page → Layer → PlotSpec` JSON 模型；matplotlib 内置渲染器；"中文期刊"主题（宋体+TNR、刻度内向、四边框、300 dpi、PDF 字体嵌入）。
- `stats/`：`@procedure` + 参数 schema 注册表，过程一个一文件；输出走自建 Pivot 模型。
- `report/`：docx 三线表、图嵌入、脚注。
- `bridge/`：Origin COM 隐藏实例（本机高保真，缺失自动降级）；SPSS 本期只做 .sav 读写，.sps 执行留 P2。
- `ui/`：`QAbstractTableModel` 虚拟化工作表，双行列头（短名/单位）。

## 当前进度（M0 已验收，M1/M2 部分落地）

- M0：骨架、数据核心、导入、工作表、工程读写 —— 10 万行 × 30 列 CSV 打开 2.1s（验收 ≤5s）。
- M1：8 个 P0 图型、主题、五种格式导出已通；Origin COM 桥代码就位待接模板。
- M2：9 个 P0 过程与 Pivot 表已通，数值与 scipy/statsmodels 交叉验证；与 SPSS 对表（1e-4）待真实数据复核。
- M3：docx 报告（三线表+图）已通；docx→PDF 的 Word COM 待接。
- M4：PyInstaller/Inno Setup 打包未开始。
