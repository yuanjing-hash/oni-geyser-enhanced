# 模型修改增强版：创意工坊发布准备

核查日期：2026-12-04。当前 1.0.36.5 已经备份并安装到本地，真实游戏验收仍待完成；Steam 创意工坊和 GitHub 均未发布。本文是发布操作指南和页面草稿，不表示已上传，也不会更改本地配置。

## 使用什么工具发布

使用独立的 **Oxygen Not Included Uploader**。在准备作为作者的账号中登录 Steam，进入“库”，筛选“工具”，找到并安装它。Klei 开发者明确指定该入口；它不是游戏模组列表中的一个发布按钮。本机已检查的 Steam 库内尚未发现该工具，账号所有权和上传权限未核实。[Klei 开发者公告](https://kleiforums.com/forums/topic/104533-modding-system-now-in-testing/)

发布操作顺序：

1. 先完成下面的工坊适配，生成单独的上传目录。目录根部应直接包含 DLL、`mod.yaml`、`mod_info.yaml`、`anim/`、许可证以及最终配置资源。不要选择复制补丁 ZIP 的根目录、整个 `mods`、源码仓库或游戏目录。
2. 准备封面、中文标题“模型修改增强版”、功能说明、冲突说明、实测兼容标签和版本日志。可先制作 512×512 的 PNG/JPG 封面，但当前上传工具的尺寸限制尚未实测；另备 2–4 张实际游戏截图。
3. 打开上传工具，新增条目（Add），指定上传目录和封面，填写标题、说明、标签，再发布（Publish）。这些动作来自模组开发文档维护者的[发布教程](https://github.com/Cairath/Oxygen-Not-Included-Modding/wiki/Publishing)；本轮没有运行上传器，按钮布局未作现场核对。
4. 首次贡献可能需要接受 Workshop 协议。未接受时条目会保持隐藏，但已接受协议的账号不能依赖这一点：首次上传前应明确确认私人可见性。完成私人条目的实际订阅下载测试后再公开。[Valve 协议和条目规则](https://partner.steamgames.com/doc/features/workshop/implementation#Legal)
5. 保存自己的新 Workshop 条目 ID。后续更新继续使用该条目，不要删除重建，也不能使用原作者的条目 ID。Workshop 条目 ID 与游戏内部 `staticID`、程序集身份、存档类型 ID 是不同概念。[Valve 创建和更新说明](https://partner.steamgames.com/doc/features/workshop/implementation)

优先使用 Klei 指定的 ONI Uploader。本次没有验证通用 SteamCMD 上传路径在 ONI 中的实际订阅兼容性，因此不提供未经验证的替代上传命令。

## 当前复制包还需要哪些适配

| 项目 | 当前状态 | 工坊发布前需要完成 |
| --- | --- | --- |
| 首次订阅配置 | 51 泉配置由复制包放到 `mods/CustomizeGeyser.json`，不在模组目录内 | 把只读默认配置随 Mod 携带，并在原配置读取之前初始化或按版本迁移；保留用户已有设置，重复启动不得重复提高产量。直接上传本地 Mod 文件夹不会自动复制该配置 |
| 版本与存档身份 | 保留 `CustomizeGeyser` 静态 ID、原程序集身份及 51 个泉 ID | 申请自己的新 Workshop 条目，同时验证内部身份与冲突策略。不要为了新发布盲目重命名存档组件 |
| 重复启用 | 本地版替代原 Customize Geyser 和 More Geysers | 工坊版测试时停用本地副本及两个前身，并给出清楚的冲突提示；不要把两个前身列为需要订阅的依赖 |
| DLC 与最低构建 | 当前资源含游戏/DLC 元素和 26 个原生动画引用 | 审计实际依赖、选择 DLC 限制或按环境过滤，并测试对应组合；不能把 `ALL` 当作已经支持所有组合 |
| 资源与许可 | 25 套独立动画；不分发 More Geysers 贴图/动画或游戏 DLL；上游许可已保留 | 只上传构建白名单资源；确定独立新增贡献的公开许可与维护者署名，补全源码仓库链接 |
| 游戏验收 | 安装文件和离线检查通过 | 私人订阅后验证干净配置、旧配置升级、重复启动、损坏配置、旧火山选择、类型切换、保存读档、动画阶段及产量周期 |

Klei 新版 metadata 文档将 `supportedContent` 自 U55 起列为弃用但兼容的字段，改用可选的 `requiredDlcIds` / `forbiddenDlcIds`；混合可选 DLC 内容还需由代码判断安装和当前存档状态。DLL Mod 使用 `APIVersion: 2`，`mod_info.yaml` 使用 UTF-8 无 BOM。当前 1.0.36.5 的旧字段仍可被读取，这里是未来工坊版要完成的兼容审计，不是本轮修改已安装 metadata 的理由。[Klei metadata 指南](https://kleiforums.com/forums/topic/158363-setting-up-mod_infoyaml-and-archived_versions/)

建议先做配置初始化与迁移，再处理工坊身份和 DLC 边界，最后进行订阅测试、准备页面并上传。当前复制包及历史导出物保持原样。

## 许可和来源说明

原 Customize Geyser 作者是 **Truinto**。其 **MIT NON-AI License** 明确允许修改与分发，同时要求保留完整版权和许可声明；额外条款限制用于训练或改进机器学习及相关数据集，不能简称为无附加条件的普通 MIT。许可文本没有写“禁止用 AI 辅助制作独立图片”。这只是对原文的范围说明，不是对所有素材权利的保证。[原作者完整许可](https://raw.githubusercontent.com/Truinto/ONI-Modloader-SimpleMods/master/LICENSE)

发布包须保留上游完整许可，并注明派生来源。独立新增代码、美术和运动数据的许可与维护者署名尚需确定；AI 辅助素材的输入、提示词和来源哈希保留在项目中。Klei 要求改编上传在没有既有授权时取得许可并按要求署名；本项目已有上游明确的分发许可，不应仅因 NON-AI 名称就自行推断必须再次联系作者。[Klei 模组规范](https://kleiforums.com/forums/topic/116697-modding-guidelines/)

旧个人迁移包可能含历史借用资源，不能作为公开上传来源。当前原创资源版不包含 More Geysers 的 DLL、贴图或动画数据；它只保留兼容旧存档的内部类型和配置。其余 26 种动画引用用户游戏已有资源，不随包分发游戏资源文件。

## 创意工坊页面草稿

**名称：模型修改增强版**

基于 Truinto 的 Customize Geyser 扩展，提供中文类型切换与 51 种间歇泉配置，保留已有泉的内部类型 ID。

- 中文改造目标及序号显示，同名火山按参数区分。
- 25 套独立动画，覆盖火山、液体泉和气体喷孔；其余类型使用游戏已有资源。
- 基础喷发流率提高 20%，休眠缩短 20%，节省时间转入活跃期。相同随机参数下，活跃时间增加约 5%–30%，包含休眠的长期平均产量增加约 26%–56%，不计超压等停喷因素。
- 修正读档后的目标选择匹配，并对已知 Mod Manager 延迟按钮排序问题提供可选兼容处理。

**冲突说明：**使用工坊版时停用本地副本、原 Customize Geyser 和 More Geysers；更新前备份存档与配置。

**来源与致谢：**原 Customize Geyser 由 Truinto 制作，完整版权与许可随包保留。新动画使用独立源素材和运动数据，AI 辅助生成过程及可编辑来源随项目记录。

发布前补全：实际配置初始化方式、实测游戏构建及 DLC 列表、GitHub 链接、独立贡献许可、维护者署名和截图。不要把这些尚未完成的内容写成已支持或已验收。
