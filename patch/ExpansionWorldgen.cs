using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using ProcGenGame;

namespace CustomizeGeyserPortable
{
    public static class ExpansionWorldgen
    {
        private static readonly string[] FoodTypes = { "sleet_wheat_geyser", "pincha_pepper_geyser", "mushroom_geyser" };
        private static FieldInfo settingsInstance;
        private static PropertyInfo foodEnabled;
        private static PropertyInfo reservoirsEnabled;
        private static PropertyInfo weights;

        public static bool FoodEnabled { get { return ReadFlag(foodEnabled); } }
        public static bool ReservoirsEnabled { get { return ReadFlag(reservoirsEnabled); } }

        public static void Install(Harmony harmony)
        {
            Type settings = AccessTools.TypeByName("CustomizeGeyser.CustomizeGeyserState");
            Type randomizer = AccessTools.TypeByName("CustomizeGeyser.RandomizerTable");
            if (settings == null || randomizer == null)
                throw new InvalidOperationException("The expanded presets require the bundled Customize Geyser options.");

            settingsInstance = AccessTools.Field(settings, "Instance");
            foodEnabled = AccessTools.Property(settings, "GenerateFoodGeysers");
            reservoirsEnabled = AccessTools.Property(settings, "GenerateResourceReservoirs");
            weights = AccessTools.Property(settings, "RNGTable");
            MethodInfo initialize = AccessTools.DeclaredMethod(randomizer, "Initialize");
            MethodInfo spawn = AccessTools.DeclaredMethod(typeof(WorldGen), "SpawnMobsAndTemplates");
            if (settingsInstance == null || foodEnabled == null || reservoirsEnabled == null || weights == null || initialize == null || spawn == null)
                throw new InvalidOperationException("The expanded world-generation options do not match the bundled game hooks.");

            Strings.Add("CustomizeGeyser.LOCSTRINGS.GenerateFoodGeysers_Title", WorkshopLocalization.Text("地图自动生成食材泉", "Generate Food Geysers"));
            Strings.Add("CustomizeGeyser.LOCSTRINGS.GenerateFoodGeysers_ToolTip", WorkshopLocalization.Text("开启后按 RNGTable 权重参与随机泉的生成。关闭时仍可在右下角切换成食材泉。修改后重启。", "Include food geysers in random geyser generation using the RNGTable weights. Food geysers can still be selected from the morph menu when disabled. Restart after changing this setting."));
            Strings.Add("CustomizeGeyser.LOCSTRINGS.GenerateResourceReservoirs_Title", WorkshopLocalization.Text("地图自动生成资源储石", "Generate Resource Reservoirs"));
            Strings.Add("CustomizeGeyser.LOCSTRINGS.GenerateResourceReservoirs_ToolTip", WorkshopLocalization.Text("开启后在新生成星体的储油石位置加入可接油井的资源储石。关闭时仍可手动切换。修改后重启。", "Generate resource reservoirs that accept an Oil Well at oil reservoir sites on newly generated planetoids. Reservoirs can still be selected from the morph menu when disabled. Restart after changing this setting."));

            harmony.Patch(initialize, prefix: Patch("BeforeInitializeWeights"), finalizer: Patch("AfterInitializeWeights"));
            harmony.Patch(spawn, postfix: Patch("AfterGenerateWorldMobs"));
        }

        private static HarmonyMethod Patch(string name)
        {
            return new HarmonyMethod(AccessTools.DeclaredMethod(typeof(ExpansionWorldgen), name));
        }

        private static bool ReadFlag(PropertyInfo flag)
        {
            object settings = settingsInstance == null ? null : settingsInstance.GetValue(null);
            return settings != null && flag != null && (bool)flag.GetValue(settings, null);
        }

        private static void BeforeInitializeWeights(out WeightOverride __state)
        {
            __state = null;
            if (FoodEnabled)
                return;
            object settings = settingsInstance.GetValue(null);
            if (settings == null)
                return;
            var table = weights.GetValue(settings, null) as Dictionary<string, int>;
            if (table != null)
                __state = new WeightOverride(table);
        }

        private static Exception AfterInitializeWeights(Exception __exception, WeightOverride __state)
        {
            if (__state != null)
                __state.Restore();
            return __exception;
        }

        private static void AfterGenerateWorldMobs(WorldGen __instance, int world)
        {
            if (!ReservoirsEnabled || __instance.SpawnData == null || __instance.SpawnData.otherEntities == null)
                return;
            var entries = __instance.SpawnData.otherEntities;
            for (int i = 0; i < entries.Count; i++)
            {
                var entry = entries[i];
                if (!String.Equals(entry.id, "OilWell", StringComparison.Ordinal))
                    continue;
                entry.id = ReservoirVariants.SelectGeneratedVariant(entry.id, __instance.data.globalWorldSeed ^ world,
                    entry.location_x, entry.location_y);
                entries[i] = entry;
            }
        }

        private sealed class WeightOverride
        {
            private readonly Dictionary<string, int> table;
            private readonly Dictionary<string, int?> original = new Dictionary<string, int?>();

            internal WeightOverride(Dictionary<string, int> table)
            {
                this.table = table;
                foreach (string id in FoodTypes)
                {
                    int weight;
                    original[id] = table.TryGetValue(id, out weight) ? (int?)weight : null;
                    table[id] = 0;
                }
            }

            internal void Restore()
            {
                foreach (KeyValuePair<string, int?> value in original)
                {
                    if (value.Value.HasValue)
                        table[value.Key] = value.Value.Value;
                    else
                        table.Remove(value.Key);
                }
            }
        }
    }
}
