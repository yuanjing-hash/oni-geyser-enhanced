using System;
using System.Reflection;
using HarmonyLib;
using UnityEngine;

namespace CustomizeGeyserPortable
{
    public static class OilReservoirMorph
    {
        private const string DirectOilId = "petroleum_reservoir_vent";
        private static readonly Tag OilWellTag = new Tag(OilWellConfig.ID);
        private static bool installed;
        private static Type morphType;
        private static FieldInfo settingsInstance;
        private static MethodInfo morphEnabled;
        private static FieldInfo selectedTag;

        public static void Install(Harmony harmony)
        {
            if (installed)
                return;

            morphType = Type.GetType("CustomizeGeyser.GeyserMorph, CustomizeGeyser");
            Type settings = Type.GetType("CustomizeGeyser.CustomizeGeyserState, CustomizeGeyser");
            if (morphType == null || settings == null)
            {
                WarnUnavailable();
                return;
            }

            settingsInstance = AccessTools.Field(settings, "Instance");
            morphEnabled = AccessTools.PropertyGetter(settings, "GeyserMorphEnabled");
            selectedTag = AccessTools.Field(morphType, "_CurrentGeyserSelectionTag");
            MethodInfo spawn = AccessTools.DeclaredMethod(morphType, "OnSpawn", Type.EmptyTypes);
            MethodInfo prefab = AccessTools.DeclaredMethod(typeof(OilWellConfig), "CreatePrefab", Type.EmptyTypes);
            if (settingsInstance == null || !settingsInstance.IsStatic || morphEnabled == null ||
                morphEnabled.ReturnType != typeof(bool) || selectedTag == null || selectedTag.FieldType != typeof(Tag) ||
                spawn == null || prefab == null)
            {
                WarnUnavailable();
                return;
            }

            harmony.Patch(spawn, prefix: Hook("BeforeMorphSpawn"));
            harmony.Patch(prefab, postfix: Hook("AddMorphToOilWell"));
            installed = true;
        }

        private static HarmonyMethod Hook(string name)
        {
            return new HarmonyMethod(AccessTools.DeclaredMethod(typeof(OilReservoirMorph), name));
        }

        private static void WarnUnavailable()
        {
            UnityEngine.Debug.LogWarning(WorkshopLocalization.Text("[CustomizeGeyserPortable] 储油石变形暂不可用：未找到匹配的原版或变形接口。", "[CustomizeGeyserPortable] Oil Reservoir morphing is unavailable. The compatible game or mod interface could not be found."));
        }

        internal static bool MorphIsEnabled()
        {
            if (!installed)
                return false;
            object settings = settingsInstance.GetValue(null);
            return settings != null && (bool)morphEnabled.Invoke(settings, null);
        }

        internal static void AddMorphToOilWell(GameObject __result)
        {
            if (__result == null || !MorphIsEnabled() || __result.GetComponent(morphType) != null)
                return;

            __result.AddOrGet<Prioritizable>();
            __result.AddComponent(morphType);
        }

        private static bool IsOilWell(GameObject source)
        {
            return source != null && source.PrefabID() == OilWellTag;
        }

        private static void BeforeMorphSpawn(Workable __instance)
        {
            if (IsOilWell(__instance.gameObject) && !((Tag)selectedTag.GetValue(__instance)).IsValid)
                selectedTag.SetValue(__instance, new Tag(DirectOilId));
        }

        internal static string GetDestinationBlockReason(GameObject source, GameObject target)
        {
            if (source == null)
                return WorkshopLocalization.Text("来源地质特征不可用。", "The source geological feature is unavailable.");
            int origin = Grid.PosToCell(source);
            if (!Grid.IsValidCell(origin) || !Grid.IsVisible(origin) ||
                Grid.Objects[origin, (int)ObjectLayer.Building] != source)
                return WorkshopLocalization.Text("先露出地质特征，再尝试变形。", "Uncover the geological feature before morphing it.");

            OccupyArea targetArea = target == null ? null : target.GetComponent<OccupyArea>();
            CellOffset[] offsets = targetArea == null ? null : targetArea.OccupiedCellsOffsets;
            if (offsets == null || offsets.Length == 0)
                return WorkshopLocalization.Text("该间歇泉类型在当前游戏内容中不可用。", "This geyser type is unavailable with the current game content.");

            Vector2I start = Grid.CellToXY(origin);
            byte world = Grid.WorldIdx[origin];
            foreach (CellOffset offset in offsets)
            {
                int x = start.x + offset.x;
                int y = start.y + offset.y;
                if (x < 0 || y < 0 || x >= Grid.WidthInCells || y >= Grid.HeightInCells)
                    return WorkshopLocalization.Text("该类型的占地超出地图范围。", "This type does not fit within the map boundaries.");
                int cell = Grid.XYToCell(x, y);
                if (Grid.WorldIdx[cell] != world || Grid.IsSolidCell(cell))
                    return WorkshopLocalization.Text("清出该类型需要的空间，再变形。", "Clear the space needed for this type before morphing.");
                GameObject building = Grid.Objects[cell, (int)ObjectLayer.Building];
                if ((building != null && building != source) ||
                    Grid.Objects[cell, (int)ObjectLayer.Plants] != null ||
                    Grid.Objects[cell, (int)ObjectLayer.AttachableBuilding] != null)
                    return WorkshopLocalization.Text("该类型的占地已有建筑或植物。请清出空间或选择其他类型。", "Buildings or plants occupy the target area. Clear the space or choose another type.");
            }
            return null;
        }

        internal static bool TryReplaceSource(GameObject source, GameObject target)
        {
            if (source == null || GetDestinationBlockReason(source, target) != null)
                return false;
            GameObject replacement = GameUtil.KInstantiate(target, source.transform.position,
                Grid.SceneLayer.BuildingBack, null, 0);
            if (replacement == null)
                return false;
            try
            {
                replacement.SetActive(true);
            }
            catch
            {
                Util.KDestroyGameObject(replacement);
                source.GetComponent<OccupyArea>().UpdateOccupiedArea();
                throw;
            }
            // OccupyArea only clears occupied cells it still owns when the source retires.
            Util.KDestroyGameObject(source);
            return true;
        }
    }
}
