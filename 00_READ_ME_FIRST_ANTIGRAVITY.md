# 00 · 极简省额度执行指令 — 请先阅读（同时附 `01_给小鲸鱼的收尾说明.txt`）

> **最高优先级硬规则（防返工）**：
> 1. **严禁**用代码重画任何图标、**严禁**重构目录结构、**严禁**改动已通过 HyperOS 4.0.2 `.arsc` 209/209 校验的 XML 资源键名。
> 2. **严禁**碰 `framework-res`、默认字体、锁屏、息屏、震动、ZRAM；保留 `customize.sh` 的 `u:object_r:system_file:s0` 与 `service.sh` 一次性退出机制。
> 3. 本包已预先融合 **633 款高质量图标**（iOS 26 Liquid Glass 57 枚全系列 + `pzcn` 89 款国内高频 App + `AOSP-Perfect-Icons` 109 款 + 小米专属兜底）进 `ksu-module/.../icons` 与 `dist/Fallback.mtz`。

---

## 一、直接收尾出包（Linux / WSL / Termux / 云端环境，1 条命令）

直接运行（**不要加 `--glass-only`**，脚本会自动保留已融合的 633 款图标，仅编译 3 个静态 RRO APK 并出包验收）：

```bash
bash build_v4.sh
```

若本机 Android SDK 不在默认路径：

```bash
ANDROID_HOME="$(dirname "$(dirname "$(find ~ /opt /usr -name aapt2 2>/dev/null | head -n 1)")")" bash build_v4.sh
```

---

## 二、零本地环境一键云端编译（GitHub Actions）

把本文件夹推送到 GitHub 仓库 → **Actions** → 运行 **Build HyperOS V4.2 iOS26 Liquid Glass (KSU + MTZ)** → 2 分钟后在 **Artifacts** 下载：
1. **主力单包 KSU Root 模块**：`dist/HyperOS_V4.2_Final_iOS_LiquidGlass_KSU.zip`
2. **同源备用 `.mtz` 主题**：`dist/HyperOS_V4.2_Final_iOS_LiquidGlass_Fallback.mtz`（当前包内版本已内置 633 款图标，可直接导入）
3. **开机后临时 `su` 图标落盘脚本**：`tools/tmp_su_apply_icons.sh`
