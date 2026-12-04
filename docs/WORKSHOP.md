# 模型修改增强版：创意工坊上传目录

## 更新现有条目

在 Uploader 选中已发布的「自定义间歇泉-模型修改增强版」条目 `3850475993`，点 **Edit**。只更新模组数据时勾 **Update Data**，选择 1.0.36.7 工坊构建内的 `content` 文件夹，然后点 **Publish!**。封面和页面资料分别由 **Update Preview Image** 和 **Update Details** 控制。

上传成功后，在 Steam 条目页打开 **改动说明（Change Notes）**，编辑本次上传生成的最新记录。更新文字可从上传目录外层的 `release-notes.txt` 复制。

## 1.0.36.6 首次上传记录

版本 **1.0.36.6**，对应作者已创建的 [创意工坊条目](https://steamcommunity.com/sharedfiles/filedetails/?id=3850475993)。本版新增配置初始化与迁移。手动安装包使用相同的 93 个运行文件，验证范围见 [验证状态](VALIDATION.md)。下列步骤也适用于重新制作上传目录。

## Uploader 直接选择什么

最终交付目录：`dist/模型修改增强版-1.0.36.6-创意工坊上传/`。

| Uploader 字段 | 选择或复制的内容 |
| --- | --- |
| 数据目录 / Content | 交付目录中的 `content` 文件夹 |
| 封面 / Preview | 同级 `preview.jpg`，1254×1254，约 437 KiB；这是宣传插画，不是游戏截图 |
| 标题 / Title | `title.txt`：模型修改增强版 |
| 介绍 / Description | `description.bbcode.txt` 全文 |
| 更新说明 | `release-notes.txt` |
| DLC 要求 | Spaced Out!（眼冒金星）；在眼冒金星模式下使用 |
| 初始可见性 | 私人 / Private，完成实际订阅和旧档测试后再公开 |

只选择 `content`，不要选择包含封面和说明的上级目录、旧复制补丁的 `mods` 文件夹、源码仓库或游戏目录。工坊资源根部直接是两个 DLL、两个 YAML、`anim/`、`defaults/` 与许可/翻译文件。上传目录不含存档、日志、安装脚本、原游戏 DLL 或 More Geysers 资源。

在 Steam“库”中显示“工具”，安装 **Oxygen Not Included Uploader**。这是 Klei 指定的工具入口；本轮没有安装或运行该工具，也没有检查账号上传权限。[Klei 开发者公告](https://kleiforums.com/forums/topic/104533-modding-system-now-in-testing/)

打开工具新增条目，填写上表，确认私人可见性，再发布。按钮布局以实际工具为准，流程参考模组开发文档维护者的[发布教程](https://github.com/Cairath/Oxygen-Not-Included-Modding/wiki/Publishing)。首次贡献可能需要接受 Workshop 协议；不要依赖协议尚未接受而自动隐藏。创建成功后保留自己的条目 ID，后续更新同一条目，不能使用两个前身的 Workshop ID。[Valve 条目和协议规则](https://partner.steamgames.com/doc/features/workshop/implementation)

## 工坊配置现在怎样工作

工坊目录携带 `defaults/CustomizeGeyser.json`，包含最终动画引用和全部 51 种泉。构建器同时生成带精确配置哈希的 `defaults/workshop-manifest.json`，只列出已知的旧动画名称迁移，不匹配任意玩家自定义名称。

- 首次没有全局配置时，初始化“文档/Klei/OxygenNotIncluded/mods/CustomizeGeyser.json”。默认预设包含流率 +20%、休眠 -20%、活跃延长约 5%–30%。
- 已有有效配置时，保留玩家数值、未知字段和额外泉 ID，补齐缺少的泉/字段，只替换清单中已知的旧动画引用；不会每次启动再次乘产量。
- 老用户保留已有自定义值，因此上述增益是新安装默认预设，不是强行覆盖所有老配置。
- 迁移或恢复损坏配置前保留原文件备份，写入失败不得破坏原件；遇到高于当前支持范围的未来配置版本，停止并给出提示，不把它降级覆盖。
- 本版初始化执行时检查当前 DLC 模式下启用的冲突副本；启用了本地同名版本或两个前身时，在配置写入前停止并提示。测试工坊条目时先停用本地副本、原 Customize Geyser 与 More Geysers，再启用自己的新条目。此检测不能替代手动停用重复版本；相同程序集的加载顺序可能使另一个版本先被采用。

前置钩子位于原配置静态初始化路径，在上游首次读取配置前执行。内部静态 ID、原程序集/存档组件身份和 51 个泉 ID 保留；Steam 新条目 ID 是另一层身份。这些行为须由离线测试及最终订阅测试分别验证，见 [验证记录](VALIDATION.md)。

## DLC 范围和测试边界

完整 51 类型引用 39 个不同元素。当前游戏数据中的 MoltenUranium 标记为 `EXPANSION1_ID`；26 个原生动画中，铝、钨、铌、钴、液硫的五个动画由 `expansion1_bundle` 提供，加载路径受眼冒金星模式控制。为了保留全部类型而不静默删减，本候选明确要求 **Spaced Out!（眼冒金星）**，不支持本体模式。检查到的这些资源没有其他 DLC 必需项，但不表示所有附加 DLC 组合已完成实际游戏测试。

工坊 profile 使用 `requiredDlcIds: [EXPANSION1_ID]`、空 `forbiddenDlcIds`、`APIVersion: 2`、最低构建 `766087`，YAML 为 UTF-8 无 BOM。旧复制版的 `supportedContent: ALL` 没有被改动。Klei 自 U55 起弃用但仍兼容该旧字段；新 profile 使用现代字段。[Klei metadata 指南](https://kleiforums.com/forums/topic/158363-setting-up-mod_infoyaml-and-archived_versions/)

创建私人条目后再验证：实际订阅下载、干净配置、已有自定义配置、重复启动、旧火山点选、中文类型切换与实际改造、保存再读档、完整动画及研究装置、喷发/休眠参数。工具和离线 fixture 不能替代这一步。

## 许可与来源

原 Customize Geyser 作者为 **Truinto**，完整 **MIT NON-AI License**、版权声明与第三方来源文件随 `content` 保留。该许可不是无附加条件的标准 MIT；其附加条款针对训练/改进机器学习及相关数据集。[原作者完整许可](https://raw.githubusercontent.com/Truinto/ONI-Modloader-SimpleMods/master/LICENSE)

25 套新增动画使用独立素材和运动数据，部分栅格图像由 AI 辅助制作，提示词和来源哈希保留在源码。本项目不据此宣称生成图像的排他版权。新独立贡献没有被自动改授 MIT、GPL 或 Creative Commons 许可，说明见随包 `CONTRIBUTIONS-NOTICE.txt`；公开源码仓库及其额外许可可在维护者确定后补充。没有虚构 GitHub 链接、作者名字或 Workshop ID。

不分发 More Geysers 的 DLL、贴图、动画或游戏原生资源文件。旧个人迁移包不应作为公开上传来源。改编分发的既有授权与署名要求见 [Klei 模组规范](https://kleiforums.com/forums/topic/116697-modding-guidelines/)。

## 可重复生成

参考 [BUILD.md](BUILD.md) 的独立工坊流程。构建只接受完成验证的 Workshop DLL、完整 V3 资源、已审核 DLC profile 和完整封面；拒绝覆盖旧输出。`release-report.json` 与 `SHA256SUMS.txt` 在 `content` 外，供上传前检查。构建本身不安装、不创建条目、不上传。
