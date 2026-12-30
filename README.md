# 精确时图 · Exactograph 0.12.0

为三星 Galaxy Watch7 制作的动态指针表盘。点一下表盘中心，青绿色的秒刻度沿秒针方向展开。再点一下，紫色的分刻度也随之展开。第三次点按，两圈刻度回到表心。

<p align="center">
  <img src="Exactograph/docs/preview.png" width="320" alt="精确时图收拢状态，青绿色秒圈、紫色分圈和蓝色时圈">
</p>

<p align="center">
  <a href="Exactograph/docs/Exactograph-Turbo-0.12.0.mp4">观看 13 秒运动模拟</a> ·
  <a href="Exactograph/turbo/">查看源码</a> ·
  <a href="history/24-0.12.0.md">阅读版本说明</a>
</p>

## 安装到手表

适用环境为 Wear OS 6、Android API 36、Watch Face Format 4。手表上的应用名称为「精准时图 · 极速」。

1. 下载 [0.12.0 主包](Exactograph/packages/Exactograph-Turbo-0.12.0.apk?raw=1)，安装到手表，在手表上打开一次「精准时图 · 极速」。
2. 注册完成后，长按当前表盘，在列表中选择「精准时图 · 极速」。在表盘设置中，可将熄屏样式设为「自动收回」或「保持展开」。
3. 如果手表提示系统注册不可用，或表盘注册槽位已满，**保留主包**，再安装 [0.12.0 备用直装包](Exactograph/packages/Exactograph-Turbo-Direct-0.12.0.apk?raw=1)，选择「精准时图 · 极速直装」。主包负责点按和数据服务，直装包无法独立提供这些功能。

[安装包 SHA-256 校验值](Exactograph/packages/Turbo-SHA256SUMS) · 已经克隆仓库的用户可在根目录运行 `(cd Exactograph && sha256sum -c packages/Turbo-SHA256SUMS)`。

## 极速版改了什么

0.12.0 将两圈刻度中一起移动的图层预先合成，稳定展开时只需移动两张整圈贴图。时间仍由系统实时提供，主刻度保留原来的 150 个动画和 0.7 秒过渡。安装包不依赖演示视频。

与 0.11.1 相比，表盘 XML 中的图片节点从 269 个降至 140 个。整圈贴图也占用了更多内存，熄屏资源估算约为 11.75 MB。**此版本为实验版**，视频是离线模拟，真机帧率、耗电和不同固件的注册兼容性仍需实测。

## 从源码构建

请先阅读[构建说明](Exactograph/turbo/README.md)。主程序、资源合成脚本和验证工具在 [turbo](Exactograph/turbo/) 中，点按服务与离线几何模型在 [focus](Exactograph/focus/) 中。

仓库保留了构建和回归测试实际读取的三个旧版 APK。0.11.1 直装包提供基础资源，0.11.1 主包和 0.10.5 直装包用于离线对照。**安装 0.12.0 时无需安装这些旧版文件。** 自行构建会使用本地签名，并覆盖工作目录中的输出包和校验清单，建议在独立副本中操作。
