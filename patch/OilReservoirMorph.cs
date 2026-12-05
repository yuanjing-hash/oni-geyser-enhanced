using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using UnityEngine;

namespace CustomizeGeyserPortable
{
    public static class OilReservoirMorph
    {
        private const string DirectOilId = "petroleum_reservoir_vent";
        private const string GeyserPrefix = "GeyserGeneric_";
        private static readonly Tag OilWellTag = new Tag(OilWellConfig.ID);
        private static bool installed;
        private static Type morphType;
        private static FieldInfo settingsInstance;
        private static MethodInfo morphEnabled;
        private static Func<List<GeyserConfigurator.GeyserType>> getTypes;
        private static FieldInfo selectedIndex;
        private static FieldInfo selectedTag;
        private static FieldInfo currentChore;
        private static FieldInfo buttonText;
        private static MethodInfo nextGeyser;

        public static void Install(Harmony harmony)
        {
            if (installed)
                return;

            morphType = Type.GetType("CustomizeGeyser.GeyserMorph, CustomizeGeyser");
            Type settings = Type.GetType("CustomizeGeyser.CustomizeGeyserState, CustomizeGeyser");
            Type geyserInfo = Type.GetType("CustomizeGeyser.GeyserInfo, CustomizeGeyser");
            if (morphType == null || settings == null || geyserInfo == null)
            {
                WarnUnavailable();
                return;
            }

            settingsInstance = AccessTools.Field(settings, "Instance");
            morphEnabled = AccessTools.PropertyGetter(settings, "GeyserMorphEnabled");
            MethodInfo geyserTypes = AccessTools.PropertyGetter(geyserInfo, "GeyserTypes");
            selectedIndex = AccessTools.Field(morphType, "_CurrentGeyserIndex");
            selectedTag = AccessTools.Field(morphType, "_CurrentGeyserSelectionTag");
            currentChore = AccessTools.Field(morphType, "_GeyserChore");
            buttonText = AccessTools.Field(morphType, "_ButtonText");
            nextGeyser = AccessTools.DeclaredMethod(morphType, "NextGeyser", Type.EmptyTypes);

            MethodInfo change = AccessTools.DeclaredMethod(morphType, "ChangeGeyserElement", new[] { typeof(GameObject), typeof(string) });
            MethodInfo spawn = AccessTools.DeclaredMethod(morphType, "OnSpawn", Type.EmptyTypes);
            MethodInfo toggle = AccessTools.DeclaredMethod(morphType, "ToggleChore", Type.EmptyTypes);
            MethodInfo menu = AccessTools.DeclaredMethod(morphType, "OnRefreshUserMenu", new[] { typeof(object) });
            MethodInfo prefab = AccessTools.DeclaredMethod(typeof(OilWellConfig), "CreatePrefab", Type.EmptyTypes);
            if (settingsInstance == null || !settingsInstance.IsStatic || morphEnabled == null ||
                morphEnabled.ReturnType != typeof(bool) || geyserTypes == null || !geyserTypes.IsStatic ||
                geyserTypes.ReturnType != typeof(List<GeyserConfigurator.GeyserType>) ||
                selectedIndex == null || selectedIndex.FieldType != typeof(int) ||
                selectedTag == null || selectedTag.FieldType != typeof(Tag) ||
                currentChore == null || currentChore.FieldType != typeof(Chore) ||
                buttonText == null || buttonText.FieldType != typeof(string) || nextGeyser == null ||
                change == null || !change.IsStatic || change.ReturnType != typeof(bool) ||
                spawn == null || toggle == null || menu == null || prefab == null)
            {
                WarnUnavailable();
                return;
            }

            getTypes = (Func<List<GeyserConfigurator.GeyserType>>)Delegate.CreateDelegate(
                typeof(Func<List<GeyserConfigurator.GeyserType>>), geyserTypes);

            // Install the checks before attaching the existing morph component to stock OilWells.
            HarmonyMethod guardChange = Hook("BeforeChange");
            guardChange.priority = Priority.First;
            harmony.Patch(change, prefix: guardChange);
            harmony.Patch(spawn, prefix: Hook("BeforeMorphSpawn"));
            harmony.Patch(toggle, prefix: Hook("BeforeToggle"));
            harmony.Patch(menu, prefix: Hook("BeforeMenu"));
            harmony.Patch(prefab, postfix: Hook("AddMorphToOilWell"));
            installed = true;
        }

        private static HarmonyMethod Hook(string name)
        {
            return new HarmonyMethod(AccessTools.DeclaredMethod(typeof(OilReservoirMorph), name));
        }

        private static void WarnUnavailable()
        {
            UnityEngine.Debug.LogWarning("[CustomizeGeyserPortable] 储油石变形暂不可用：未找到匹配的原版或变形接口。");
        }

        internal static bool MorphIsEnabled()
        {
            if (!installed)
                return false;
            object settings = settingsInstance.GetValue(null);
            return settings != null && (bool)morphEnabled.Invoke(settings, null);
        }

        private static void AddMorphToOilWell(GameObject __result)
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

        private static bool BeforeToggle(Workable __instance)
        {
            GameObject source = __instance.gameObject;
            if (!IsOilWell(source) || currentChore.GetValue(__instance) != null)
                return true;

            return MorphIsEnabled() && BlockReason(source, GetSelectedId(__instance)) == null;
        }

        private static bool BeforeMenu(Workable __instance)
        {
            GameObject source = __instance.gameObject;
            if (!IsOilWell(source))
                return true;
            if (!MorphIsEnabled())
                return false;

            string reason = BlockReason(source, GetSelectedId(__instance));
            if (reason == null || currentChore.GetValue(__instance) != null)
                return true;

            UserMenu menu = Game.Instance.userMenu;
            menu.AddButton(source, new KIconButtonMenu.ButtonInfo("action_morph_geyser", "变形间歇泉至",
                null, global::Action.NumActions, tooltipText: reason, is_interactable: false), 1f);
            var changeSelection = (System.Action)Delegate.CreateDelegate(typeof(System.Action), __instance, nextGeyser);
            menu.AddButton(source, new KIconButtonMenu.ButtonInfo("action_morph_type",
                (string)buttonText.GetValue(__instance), changeSelection, global::Action.NumActions,
                tooltipText: "切换变形目标"), 2f);
            return false;
        }

        private static bool BeforeChange(GameObject __0, string __1, ref bool __result)
        {
            if (!IsOilWell(__0))
                return true;
            if (MorphIsEnabled() && BlockReason(__0, __1) == null)
                return true;

            __result = false;
            return false;
        }

        private static string GetSelectedId(Workable morph)
        {
            Tag selection = (Tag)selectedTag.GetValue(morph);
            if (selection.IsValid)
                return MorphLabels.Normalize(selection.Name);
            var types = getTypes();
            int index = (int)selectedIndex.GetValue(morph);
            return types != null && index >= 0 && index < types.Count ? types[index].id : null;
        }

        private static string BlockReason(GameObject source, string destination)
        {
            int origin = Grid.PosToCell(source);
            if (!Grid.IsValidCell(origin) || !Grid.IsVisible(origin) ||
                Grid.Objects[origin, (int)ObjectLayer.Building] != source)
                return "先露出储油石，再尝试变形。";

            BuildingAttachPoint attachment = source.GetComponent<BuildingAttachPoint>();
            if (attachment == null || attachment.points == null || attachment.points.Length == 0)
                return "这座储油石的连接点不可用。";
            foreach (BuildingAttachPoint.HardPoint point in attachment.points)
                if (point.attachedBuilding != null)
                    return "先拆除油井盖或取消其施工蓝图，再变形储油石。";

            OccupyArea sourceArea = source.GetComponent<OccupyArea>();
            int[] occupied = sourceArea == null ? null : sourceArea.GetOccupiedGridCells();
            if (occupied == null || occupied.Length == 0)
                return "这座储油石的占地不可用。";
            foreach (int cell in occupied)
                if (Grid.IsValidCell(cell) && Grid.Objects[cell, (int)ObjectLayer.AttachableBuilding] != null)
                    return "先拆除油井盖或取消其施工蓝图，再变形储油石。";

            if (String.IsNullOrEmpty(destination))
                return "先选择一个可用的间歇泉类型。";
            if (String.Equals(MorphLabels.Normalize(destination), "SmallReefGeyser", StringComparison.OrdinalIgnoreCase))
                return GetDestinationBlockReason(source, Assets.GetPrefab(new Tag("SmallReefGeyser")));

            // Use the same ID-to-prefab mapping as the upstream morph method.
            string prefabId = destination.StartsWith(GeyserPrefix, StringComparison.Ordinal)
                ? destination : GeyserPrefix + destination;
            GameObject target = Assets.GetPrefab(new Tag(prefabId));
            if (target == null || target.GetComponent<Geyser>() == null)
                return "该间歇泉类型在当前游戏内容中不可用。";
            return GetDestinationBlockReason(source, target);
        }

        internal static string GetDestinationBlockReason(GameObject source, GameObject target)
        {
            if (source == null)
                return "来源地质特征不可用。";
            int origin = Grid.PosToCell(source);
            if (!Grid.IsValidCell(origin) || !Grid.IsVisible(origin) ||
                Grid.Objects[origin, (int)ObjectLayer.Building] != source)
                return "先露出地质特征，再尝试变形。";

            OccupyArea targetArea = target == null ? null : target.GetComponent<OccupyArea>();
            CellOffset[] offsets = targetArea == null ? null : targetArea.OccupiedCellsOffsets;
            if (offsets == null || offsets.Length == 0)
                return "该间歇泉类型在当前游戏内容中不可用。";

            Vector2I start = Grid.CellToXY(origin);
            byte world = Grid.WorldIdx[origin];
            foreach (CellOffset offset in offsets)
            {
                int x = start.x + offset.x;
                int y = start.y + offset.y;
                if (x < 0 || y < 0 || x >= Grid.WidthInCells || y >= Grid.HeightInCells)
                    return "该类型的占地超出地图范围。";
                int cell = Grid.XYToCell(x, y);
                if (Grid.WorldIdx[cell] != world || Grid.IsSolidCell(cell))
                    return "清出该类型需要的空间，再变形储油石。";
                GameObject building = Grid.Objects[cell, (int)ObjectLayer.Building];
                if ((building != null && building != source) ||
                    Grid.Objects[cell, (int)ObjectLayer.Plants] != null ||
                    Grid.Objects[cell, (int)ObjectLayer.AttachableBuilding] != null)
                    return "该类型的占地已有建筑或植物。请清出空间或选择其他类型。";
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
