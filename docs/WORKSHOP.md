# Workshop release preparation

This is a preparation document and description draft. It is not an uploaded Workshop item, and no GitHub remote or release is created by these build scripts.

## Distribution work before an upload

- The current copy/paste package supplies `mods/CustomizeGeyser.json` alongside `mods/local/CustomizeGeyserComplete`. Workshop subscription does not perform this manual copy. A Workshop build needs an explicit, tested configuration bootstrap/migration mechanism or clear manual configuration instructions.
- This fork deliberately retains the original assembly/component identity and `CustomizeGeyser` static ID for save compatibility. The Workshop listing must state the conflict with the original Customize Geyser. A new publication identity must be decided and tested without silently breaking saved components.
- Do not enable the migrated More Geysers implementation alongside this fork. Preserve its old IDs so existing objects resolve to this configuration.
- Preserve Truinto's full copyright and MIT NON-AI License in every distributed derivative. Record the intended license for independent new contributions before publishing. Retain AI-art provenance and the source files needed to reproduce the new animations.
- Upload only the new artifact that passes the original-resource checks. The earlier personal migration ZIP contains copied resources and is not the public release package.
- Complete the exact-version acceptance record. A successful source build is not evidence that all game/DLC combinations work.

## Description draft

Title: 模型修改增强版

基于 Truinto 的 Customize Geyser 扩展，提供完整中文类型切换与 51 种间歇泉配置。保留已有泉的内部类型 ID，方便在原殖民地中继续使用。

功能范围：

- 中文改造目标及序号显示，区分不同参数的同名火山。
- 25 套原创动画，包括火山、液体泉和气体喷孔；其余类型引用游戏已有资源。
- 基础喷发流率提高 20%，休眠时长缩短 20%，缩短的时间转入活跃期，完整周期长度保持原值。活跃时长增加约 5%–30%；包含休眠的长期平均产量增加约 26%–56%（不计超压等停喷因素）。
- 修正读档后的目标选择匹配，并对已知 Mod Manager 延迟按钮排序问题提供可选兼容处理。

兼容提示：

- 使用本版本时停用原 Customize Geyser 和被接管的 More Geysers。
- 配置需要兼容的游戏版本及对应 DLC 资源；请以发布时的实测列表为准。
- 更新前备份存档和配置。首次安装的配置投放方式以最终发布版说明为准。

致谢与来源：

原 Customize Geyser 由 Truinto 制作，原许可声明随包保留。新动画使用独立制作的源素材与运动数据，不包含 More Geysers 的贴图或动画数据。原创素材的 AI 辅助生成过程、制作输入与可编辑源码随项目记录。

Release status: draft; insert exact verified game build, DLC list, source repository URL and configuration installation method only after they exist and have been tested.
