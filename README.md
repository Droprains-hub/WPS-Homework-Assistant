# WPS 作业助手

WPS 作业助手是一款 Windows 桌面工具，用于把 WPS 练习包中的参考答案复制到对应的作答文件夹，并检查写入结果。

## 下载

[下载 v1.0.0 Windows 64 位 ZIP](https://github.com/Droprains-hub/WPS-Homework-Assistant/releases/download/v1.0.0/WPS-Homework-Assistant_v1.0.0_win64.zip) · [查看发布记录](https://github.com/Droprains-hub/WPS-Homework-Assistant/releases)

适用于 64 位 Windows 10 / 11。解压后可以直接运行，无需安装 Python。

## 使用方法

1. 解压 ZIP，双击 `dist/WPS作业助手.exe`。
2. 选择包含「参考答案」和「作答文件」子目录的练习包路径，填写包编号，例如 `wps000000001`。
3. 点击「只读预览」，确认待写入的文件。
4. 点击「开始执行」并确认覆盖，完成后查看运行日志或点击「打开作答目录」。

正式执行会覆盖参考答案对应的同名作答文件，且不会自动备份。如需保留旧作答，请先备份作答目录。

## 文件校验

- 复制后逐文件核对 MD5，并抽检 `.docx`、`.xlsx`、`.pptx` 的可打开性。
- 可在界面中启用「校验原始素材快照」。运行日志默认保存在 `~/Documents/wpsa_logs/`。
- 发布包的 SHA-256 可在 [v1.0.0 发布说明](https://github.com/Droprains-hub/WPS-Homework-Assistant/releases/tag/v1.0.0)中查看。

## 许可证

本项目采用 MIT 许可证，完整文本见发布包内的 `LICENSE`。
