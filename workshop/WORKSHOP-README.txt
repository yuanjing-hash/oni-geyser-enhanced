自定义间歇泉 - 模型修改增强版 1.0.36.12 — 工坊配置说明

需要 Spaced Out!（眼冒金星）并在眼冒金星模式下使用。
先停用本地同名模组、原 Customize Geyser 与 More Geysers，再启用本工坊条目并按提示重启。
不要依赖自动冲突检测来处理重复启用；相同程序集的装载顺序可能先采用另一个版本。

配置文件：
  文档/Klei/OxygenNotIncluded/mods/CustomizeGeyser.json
如果“文档”被重定向到 OneDrive 或其他盘，以系统实际文档目录为准。

首次没有此文件时，模组会写入随包 defaults/CustomizeGeyser.json 中的完整 57 泉默认配置。
默认预设包含基础喷发流率增加 20%、休眠缩短 20%，省下的休眠时间转入活跃期。

已有有效配置时：
  - 保留玩家已有的数值、未知字段和额外泉 ID；不会强行覆盖为新的平衡值。
  - 补齐缺少的泉定义和配置字段。
  - 只替换 defaults/workshop-manifest.json 中明确列出的旧动画名，玩家其他自定义动画名保持不变。
  - 兼容已知配置版本到 Version 13，并规范到 13；不会每次启动再次乘产量。
  - 如果配置的 Version 高于 13 或不是支持的版本，保留原件并停止，提示更新模组或恢复兼容配置。

配置合并或损坏恢复前，会把原文件完整备份到：
  文档/Klei/OxygenNotIncluded/mods/CustomizeGeyserWorkshopBackups/
文件名形式：CustomizeGeyser-UTC时间-唯一编号.json。
只有确认备份内容一致后才替换配置。若备份或写入失败，停止并保留原件；损坏文件的备份不等于健康配置。
配置已符合要求时再次启动不会重复改写或再次提高产量。

手动恢复：
  1. 退出游戏，复制保留当前 CustomizeGeyser.json。
  2. 从上述备份目录选择确认有效的旧配置，复制回 mods/CustomizeGeyser.json。
  3. 若还要退回旧模组，先停用本工坊条目并恢复对应旧版，再启动。
重新启用本工坊版本会再次执行必要的缺项/旧动画迁移；恢复损坏配置无法消除损坏原因。

1.0.36.7 修复自定义调谐更改周期后，间歇泉休眠状态与倒计时脱节的问题。

1.0.36.9 新功能
  - 食材泉会喷出冰霜小麦粒、针椒或蘑菇，采用原版烹饪原料的初始温度。
  - 已露出的储油石可用右侧「储层类型」和「切换储层」切换资源。新储石使用原版油井，液体排向地面。储石油石产的是精炼石油。
  - 配置及 Mod Manager 选项中的 GenerateFoodGeysers 和 GenerateResourceReservoirs 默认关闭。重启后按各自选项参与新地图生成。食材的 RNGTable 单项权重可以另外调整。
  - 潮汐泉的切换选项要求启用海洋行星包。

1.0.36.10 统一切换菜单
  - 已露出的泉和储石都能用右下角的间歇泉改造菜单选择 57 种配置泉、原版储油石及 10 种资源储石。
  - 启用海洋行星包时，原版潮汐泉也会列出。食材、储石生成选项关闭，或随机权重为零时，仍可手动切换。
  - 储石保留单独的储层快捷按钮。已安装相关设备或留有施工蓝图时，先移除设备或取消蓝图。

1.0.36.12 热气裂缝
  - 启用海洋行星包的存档可以在原有菜单中双向改造热气裂缝。裂缝沿用原版水下排气、硫磺累积和海洋钻机。已有钻机或蓝图时，先移除设备或取消蓝图；积满的硫磺需要先在水下疏通。

English · Workshop installation

Enable the Workshop mod after disabling a duplicate local install, the original Customize Geyser and More Geysers. Restart if prompted. This build requires Spaced Out! (game build 766087 or later). Tidal Spring and Thermal Gas Fissure conversion require The Aquatic Planet Pack in the current save. Harvest a full sulfur buildup underwater before morphing the fissure. Remove its Marine Drill or cancel the blueprint before conversion.

Oil Wells extract automatically below full backpressure. Once full, pumping stops until a duplicant releases the pressure.

The game language selects Chinese or English automatically. The Chinese and English geyser catalogs are included in the docs folder.

Optional settings live in Documents/Klei/OxygenNotIncluded/mods/CustomizeGeyser.json. Existing custom settings take precedence. The mod backs up a configuration before replacing or migrating it.
