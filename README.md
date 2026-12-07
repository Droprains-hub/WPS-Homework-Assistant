# WPS 作业助手

WPS 作业助手是一款 Windows 桌面工具，用于把 WPS 练习包中的参考答案复制到对应的作答文件夹，并检查写入结果。

## 下载

[下载 v1.0.0 Windows 64 位 ZIP](https://github.com/Droprains-hub/WPS-Homework-Assistant/releases/download/v1.0.0/WPS-Homework-Assistant_v1.0.0_win64.zip) · [查看发布记录](https://github.com/Droprains-hub/WPS-Homework-Assistant/releases)

适用于 64 位 Windows 10 / 11。解压后可以直接运行，无需安装 Python。

## 使用方法

1. 解压 ZIP，双击 `dist/WPS作业助手.exe`。
2. 选择练习包所在的文件夹，填写包编号。例如，文件夹中有 `wps000000001_参考答案` 和 `wps000000001_作答文件` 时，填写 `wps000000001`。
3. 点击「只读预览」，确认待写入的文件。
4. 点击「开始执行」并确认覆盖，完成后查看运行日志或点击「打开作答目录」。

正式执行会覆盖参考答案对应的同名作答文件，且不会自动备份。如需保留旧作答，请先备份作答目录。

## 文件校验

- 复制后逐文件核对 MD5，并抽检 `.docx`、`.xlsx`、`.pptx` 的可打开性。
- 可在界面中启用「校验原始素材快照」。运行日志默认保存在 `~/Documents/wpsa_logs/`。
- 如需核对下载文件的 SHA-256，可在 Windows PowerShell 中运行以下命令，并与 [v1.0.0 发布说明](https://github.com/Droprains-hub/WPS-Homework-Assistant/releases/tag/v1.0.0)中的校验值比对。

  ```powershell
  Get-FileHash -Algorithm SHA256 -LiteralPath .\WPS-Homework-Assistant_v1.0.0_win64.zip
  ```

## 从源码运行

在 Windows 上使用 Python 3.13 或更新版本。图形界面需要 Tkinter。在仓库根目录运行以下命令。

```powershell
python -m pip install -r requirements.txt
python wps_exam_gui.py
```

命令行支持只读预览和自定义练习包路径。

```powershell
python wps_exam.py --root "D:\WPS\wpsexam" --package-id wps000000001 --dry-run
python wps_exam.py --help
```

## 测试和构建

```powershell
python -m unittest discover -v
python -m pip install -r requirements-build.txt
python build.py
```

构建产物位于 `dist/WPS作业助手.exe`。GitHub Actions 会在 Windows 上运行单元测试。

## 项目文件

| 路径 | 用途 |
| --- | --- |
| `wps_exam_gui.py`、`启动WPS作业助手.pyw` | 桌面界面和双击启动入口 |
| `wps_exam.py` | 命令行入口 |
| `wps_core/` | 练习包扫描、文件复制、校验和命令行逻辑 |
| `test_wps_exam.py` | 自动化测试 |
| `build.py`、`WPS作业助手.spec` | Windows EXE 构建配置 |
| `.github/workflows/tests.yml` | GitHub Actions 测试流程 |

## 更新日志与许可证

查看 [CHANGELOG.md](CHANGELOG.md) 了解版本变化。项目使用 [MIT 许可证](LICENSE)。
