# 量化交易系统（MVP）

面向 A 股 ETF 的低频量化系统：拉数据 → 回测 → 输出净值/指标 → 输出最新一期调仓建议。

## 功能概览

- 数据模块：ETF 列表、ETF 日线、指数日线（AkShare + 本地缓存）
- 策略模块：动量轮动 + 风险惩罚（周/月频，Top N）
- 回测模块：低频再平衡、交易记录、净值曲线与指标
- 风控模块：最大持仓数、单标的最大仓位、趋势过滤（可选）
- 报表输出：控制台 + CSV/Excel/Markdown

## 目录结构

```
data/        # 数据下载与缓存
strategies/  # 策略实现
backtest/    # 低频回测引擎
risk/        # 风控规则
report/      # 报表生成
main.py      # 主入口
```

## 运行方式

安装依赖：

```
pip install -e .
```

运行：

```
python main.py
```

输出位置：

- `report/output/nav.csv`
- `report/output/trades.csv`
- `report/output/report.xlsx`
- `report/output/report.md`

## 配置入口

在 `main.py` 中调整：

- `AppConfig`：标的池、时间范围、指数代码
- `MomentumConfig`：动量窗口、调仓频率、Top N
- `RiskConfig`：最大持仓数、单标的最大仓位、趋势过滤
- `BacktestConfig`：初始资金、交易成本


## 备注

- 本项目默认使用 AkShare 免费接口并缓存到 `data/cache`。
- 不接券商 API，仅输出调仓建议，用户手动下单。
