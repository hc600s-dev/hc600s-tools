# GpsProbe — 通过 app_process 直接发起 GNSS 定位请求（无需装 APK）

用途：验证 GNSS HAL / MNLD / 驱动链路（`dumpsys location` + logcat tag `GpsProbe`）。
2026-12-31 室内实测：MNLD `/dev/stpgps` 打开成功、NMEA 每秒回传，但 45 s 内 0 星/无 fix（需室外复测）。

## 构建（Windows，JDK 18 + Android SDK build-tools 35）

```powershell
cd hc600s-tools\gpsprobe
$dir = (Get-Location).Path
$sdk = "$env:LOCALAPPDATA\Android\Sdk"
$jar = "$sdk\platforms\android-36\android.jar"
javac --release 8 -cp $jar -d "$dir\classes" "$dir\GpsProbe.java"
jar cf "$dir\probe.jar" -C "$dir\classes" .
& "$sdk\build-tools\35.0.0\d8.bat" --min-api 30 --lib $jar --output $dir "$dir\probe.jar"
adb push "$dir\classes.dex" /data/local/tmp/gpsprobe.dex
```

需要把 `Sdk` 路径换成你本机实际安装的位置（上面的 `%LOCALAPPDATA%\Android\Sdk` 是默认值）。

## 运行（必须用 adb shell 的 uid 2000，不能用 adb root / su）

```bash
adb shell 'logcat -c; cd /data/local/tmp; CLASSPATH=/data/local/tmp/gpsprobe.dex nohup app_process /system/bin hc.GpsProbe >/data/local/tmp/gpsprobe.out 2>&1 &'
sleep 10
adb shell 'logcat -d -s GpsProbe; dumpsys location | grep -E "gps provider:|mStarted=|Total number of sv status|Number of location reports"'
```

注意：
- `adb root` 后必须 `adb unroot`；uid 0 会被 LocationManager 以 `invalid package "android" for uid 0` 拒绝。
- 45 s 后自动退出；`dumpsys location` 的 GNSS_KPI 可看 location reports / sv status 计数。
