# 次元裂痕 GOTY Tracker

[公开网站](https://q1216081403.github.io/goty-tracker/) · [同步与部署日志](https://github.com/q1216081403/goty-tracker/actions)

## 本地运行

```powershell
python -m pip install -r requirements.txt
python scripts/check.py
python -m unittest discover -s scripts
python -m http.server 8765 --bind 127.0.0.1 --directory site
```

用浏览器打开 http://127.0.0.1:8765/。现有 JSON 可离线复用，封面通常来自远程站点。

## 来源和统计

- [ResetEra 2026](https://www.resetera.com/threads/2026-video-game-awards-season-tracking-and-discussion-thread.1661068/) 和 [2025](https://www.resetera.com/threads/2025-video-game-awards-season-tracking-and-discussion-thread.1348411/) 采用主帖公布的分母和每部游戏的来源清单。并列获奖按主帖分别记给对应游戏，媒体评选与读者评选有独立条目。两季参考值分别为 120/156 和 517/736。
- [Meta Awards](https://metaawards.org/goty/) 用于补齐 2014–2024 的历史档案。按获奖作标识、媒体名称、国家与链接去除完全重复记录，分母为剩余条目。部分旧记录回链到 Game Awards Tracker 的网页归档。
- [GOTY INDEX](https://gotyindex.github.io/) 用于核对近期覆盖和补充个别封面。获奖计数未并入口径。GOTY INDEX 标注 CC BY-NC 4.0。
- 年度与历史使用竞赛排名，同值并列占同一名次。历史榜统一比较各年度游戏条目，按获奖数或各自年度的未舍入获奖率排序。每年的分母继续沿用该年口径。机构榜在所选年份区间内汇总，每家有明确署名的公司均计全额。
- 数据范围限于公开来源记录。没有确证的中文名、发售年份、公司和封面可能缺省。奖项链接可能指向转载、视频或存档。外部链接的可用性随来源变化。

- 缺失或失效的封面链接经 [GameDB](https://github.com/LizardByte/GameDB) 与 [IGDB](https://www.igdb.com/) 的游戏和版本记录核对。浏览器遇到加载失败的封面时显示游戏简称。

## 维护

- GitHub Actions 每小时第 8 和 38 分钟尝试同步，平台排队可能造成延迟。Actions 中可手动运行 **Sync and publish**。GitHub Pages 的来源设置为 **GitHub Actions**。
- `python scripts/sync.py` 更新 UTC 当前年份，并在上半年继续跟踪上一季，`--year 2026` 可以指定年份。首次重建用 `--bootstrap`，历史年份已有缓存时直接复用。
- 逐条 JSON 保存在 `site/data/seasons/`。变更记录位于 `site/data/changes.json`，版本快照位于 `snapshots/`。HTTP、解析、条目异常或总数下降时保留上一次有效数据，并发布同步失败状态。确认上游确有删改后，维护者可移走相应缓存再运行采集。
- 年份由系统时间计算。新季会尝试从 ResetEra 游戏版面识别年度主帖。若改名或尚未发布，将显示等待/异常状态。已知主帖可在 `scripts/sync.py` 的 `THREADS` 配置。
- `python scripts/enrich.py` 补充 Meta Awards 游戏资料，`python scripts/steam.py` 补充严格匹配到的 Steam 游戏封面和本地化名称，另可用 `python scripts/wikidata.py` 补充 Wikidata CC0 标签。人工核实字段进入 `metadata.json`。编辑该文件后运行 `python scripts/sync.py --build-only`，再提交数据索引。设置 `metadata.json` 的 `_bilibili` 即可显示 B 站主页入口。
- 日常流程只依赖 GitHub Actions 和公开数据源。公开站点无需账号。大陆网络和 B 站内置浏览器的实际访问取决于访问环境，尚未完成真机验证。

