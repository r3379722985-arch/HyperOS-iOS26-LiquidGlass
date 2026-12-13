# HyperOS V4.2 · iOS 26 Liquid Glass（多源图标融合版 · GitHub/小鲸鱼就绪）

> **一句话现状**：209/209 项 HyperOS 4.0.2 `.arsc` RRO 校验已通过，且已预先融合 **iOS 26 Liquid Glass 原版系统图标 + 国内主流 App 完美图标库（`pzcn` + `AOSP-Perfect-Icons`）** 到 `ksu-module/system/product/media/theme/default/icons` 与备用 `.mtz` 中；只需在 Linux/GitHub Actions（带 Android SDK）下运行 `bash build_v4.sh` 编译出 3 个 RRO APK，即可产出最终 `KSU.zip`！

---

## ✅ 已发布：v4.2.1（成品直下，无需自己编译）

> **下载**：https://github.com/r3379722985-arch/HyperOS-iOS26-LiquidGlass/releases/tag/v4.2.1

| 文件 | 说明 |
|---|---|
| `HyperOS_V4.2.1_Final_iOS_LiquidGlass_KSU.zip` | 主力 KernelSU/APatch 模块，刷入后**重启**生效 |
| `HyperOS_V4.2.1_Final_iOS_LiquidGlass_Fallback.mtz` | 同源备用主题包，可直接导入主题商店 |
| `tmp_su_apply_icons.sh` | 开机后临时 `su` 落图标脚本 |

**v4.2.1 修复**：`miui-ext-icons` 的 `targetPackage` 原为 `android.miui`，但本机 `framework-ext-res.apk` 真实包名是 `com.miui.rom`，导致这 68 枚状态栏/音量图标**永不注册且静默无报错**。现已改为 `com.miui.rom`，白名单顶层键同步更名，209/209 ARSC 校验仍全绿。

---


## 一、零本地环境一键出包（最推荐：GitHub Actions 云端编译）

1. 将本文件夹推送到你的 GitHub 仓库（公开或私有均可）；
2. 打开仓库 **Actions** → 选择 **Build HyperOS V4.2 iOS26 Liquid Glass (KSU + MTZ)** → 点 **Run workflow**；
3. 等待约 2 分钟，直接在 **Artifacts** 下载：
   - `dist/HyperOS_V4.2_Final_iOS_LiquidGlass_KSU.zip`（KernelSU 主力单包）
   - `dist/HyperOS_V4.2_Final_iOS_LiquidGlass_Fallback.mtz`（备用 `.mtz` 主题包）
   - `tools/tmp_su_apply_icons.sh`（临时 `su` 图标落盘脚本）

## 二、Linux / WSL / Termux / 小鲸鱼环境一键出包

```bash
bash build_v4.sh
```
*(脚本会自动保留已融合好的多源图标包、编译 3 个静态 RRO APK、打包 `KSU.zip` 与备用 `.mtz`，并执行 `verify_v4.py --check-zip` 全量验收。)*

## 三、已修复的关键问题（相对原始 V4.2）

- **修复 `ios26_lg_` 命名前缀 Bug**：原 `import_iconpack.py` 将 `ios18_*` 错升为 `ios26_*`，漏掉了 `SysAdminDoc/iOSIconPack` 全部 57 枚真实 `ios26_lg_*` 液态玻璃图标；现已精准命中全部 57 枚 `ios26_lg_*`。
- **修复国内 App 缺图问题**：融合 `pzcn/Perfect-Icons-Completion-Project` 国内高频 App 完美图标 + `TsinbeiLabs/AOSP-Perfect-Icons` + `SysAdminDoc/iOSIconPack` iOS 26 液态玻璃，并统一裁切至 `176×176` Apple 连续曲率超椭圆 + 液态玻璃描边。
- **修复 4 处导入器隐患**：保留小米 `PeopleActivity`/`TwelveKeyDialer` Activity 级映射不互盖、新增 `.apk` 二进制 AXML 解析与 `component-map.json` 解析、无 Pillow 时严禁将非 PNG 写成 `.png`、修正小黑盒包名为 `com.max.xiaoheihe`、保留已预融合图标不被空目录误覆盖。
- **修复备用 `.mtz` 打包规范**：升级 `<uiVersion>18</uiVersion>` + `<miuiAdapterVersion>5.0</miuiAdapterVersion>`、全部外层条目使用真 `STORED`（Method 0）、同步打包 `miui.systemui.plugin` 与 `nightmode/miui.systemui.plugin`。
- **补齐 `.github/workflows/build.yml`**：真正实现 GitHub Actions 一键免费云端编译 RRO。
