using System;
using System.Collections.Generic;
using System.IO;
using System.Reflection;

namespace CustomizeGeyserPortable
{
    public static class WorkshopEntry
    {
        // Injected before BaseSettings<T>.TryLoad in the original generic .cctor.
        public static void Ensure(string gameRoot)
        {
            string location = typeof(WorkshopEntry).Assembly.Location;
            if (String.IsNullOrEmpty(location) || !Path.IsPathRooted(location) || !File.Exists(location))
                throw new InvalidOperationException(WorkshopLocalization.Text("模型修改增强版：无法找到物理模组目录，配置未修改。请验证订阅文件并停用重复副本。", "Customize Geyser Enhanced could not locate its mod folder. Configuration was not changed. Verify the subscribed files and disable duplicate copies."));
            string root = Path.GetDirectoryName(location);
            Global global = Global.Instance;
            if (global == null || global.modManager == null || global.modManager.mods == null)
                throw new InvalidOperationException(WorkshopLocalization.Text("模型修改增强版：加载器尚未提供模组列表，配置未修改。请重启游戏并检查重复启用的模组。", "Customize Geyser Enhanced could not get the mod list from the loader. Configuration was not changed. Restart the game and check for duplicate enabled mods."));
            var entries = new List<WorkshopBootstrap.ModDescriptor>();
            foreach (KMod.Mod mod in global.modManager.mods)
                entries.Add(new WorkshopBootstrap.ModDescriptor {
                    Id = mod.label.id, StaticId = mod.staticID, ContentPath = mod.ContentPath,
                    Enabled = mod.IsEnabledForActiveDlc()
                });
            WorkshopBootstrap.CheckConflicts(root, entries);
            string result = WorkshopBootstrap.Prepare(Path.Combine(gameRoot, "mods", "CustomizeGeyser.json"),
                Path.Combine(root, "defaults", "CustomizeGeyser.json"), Path.Combine(root, "defaults", "workshop-manifest.json"));
            UnityEngine.Debug.Log("[CustomizeGeyserPortable] Workshop configuration: " + result + ". Previous changed files are retained in mods/CustomizeGeyserWorkshopBackups.");
        }
    }
}
