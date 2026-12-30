# 精准时图 · 极速 0.12.0

Galaxy Watch7，Android API 36，WFF 4，版本代码 22。以 0.11.1 直装包的已签名资源和 focus 的点击服务为输入。详情见[开发复盘](../../history/24-0.12.0.md)。

## 安装与比较

在手表安装[主包](../packages/Exactograph-Turbo-0.12.0.apk)，打开「精准时图 · 极速」一次，等待注册后从表盘列表选择。系统注册不可用时保留主包并安装[备用直装包](../packages/Exactograph-Turbo-Direct-0.12.0.apk)，然后选择「精准时图 · 极速直装」。直装版需要主包提供点按和数据服务。[SHA-256](../packages/Turbo-SHA256SUMS)

本版使用独立包名 io.github.u2608532108.turbodial 和新测试证书，可与流畅版并存。若 Push 槽位已满，可用直装版。切回「精准时图 · 流畅」即可比较。中心依次点按，分别展开秒带、展开分带、收回双带。优先观察首次展开前半秒、连续点击反向时和稳定走时跨整秒时的表现。

## 构建

在仓库的 Exactograph/turbo 目录运行。需要 JDK 21、Python 3、Pillow、NumPy、zip、unzip 和 FFmpeg。沿用 focus 的 SDK 目录约定，在 DIAL_SDK 下放置 android-36/android.jar 和 android-16 目录中的 Build Tools 36。可用 ANDROID_JAR、BUILD_TOOLS 覆盖路径。设置 DIAL_KEY 和 DIAL_PASS 可复用自己的签名。默认在被忽略的 build/keys 下生成测试密钥，私钥不入库。

```sh
bash ../focus/deps.sh
bash build.sh
python3 simulate.py
```

compose.py 按 SHA-256 锁定 0.11.1 直装包。使用 AndroidManifest.xml、src 下两个入口和从 focus/src 复制到 build/shared 的四个服务源文件构建。verify.py 读取成品并核对 XML 和图层，同时复用 focus 的交互测试。simulate.py 复用 focus 的离线几何模型，包含 0.10.5 直装包对照依赖。模拟视频的帧率由 FFmpeg 指定。
