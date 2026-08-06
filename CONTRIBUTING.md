# Contributing

欢迎提交 issue 和 pull request。

1. 保持 Skill 本体位于 `skills/arxiv-research-tracker/`，不要把仓库级文档放进 Skill 目录。
2. 抓取器保持 Python 标准库实现，避免为简单功能增加安装依赖。
3. 新行为需要添加离线 fixture 或单元测试，不要让 CI 依赖 arXiv 网络可用性。
4. 修改后运行 `python -m unittest discover -s tests -v`。
5. 保留 `NOTICE` 和上游许可证文件中的归属信息。
