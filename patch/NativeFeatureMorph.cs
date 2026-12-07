using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using UnityEngine;

namespace CustomizeGeyserPortable
{
    public static class NativeFeatureMorph
    {
        private static MethodInfo originalTypes;
        private static Func<List<GeyserConfigurator.GeyserType>> readTypes;
        private static Func<bool> morphEnabled;
        private static Action<GameObject> attachMorph;
        private static FieldInfo selectedIndex;
        private static FieldInfo activeChore;
        private static FieldInfo showMenu;
        private static FieldInfo buttonText;
        private static MethodInfo nextGeyser;
        private static bool installed;

        public static void Install(Harmony harmony)
        {
            if (installed)
                return;

            Type morph = AccessTools.TypeByName("CustomizeGeyser.GeyserMorph");
            Type info = AccessTools.TypeByName("CustomizeGeyser.GeyserInfo");
            Type morphPatch = AccessTools.TypeByName("CustomizeGeyser.MorphPatch");
            MethodInfo create = AccessTools.Method(typeof(SmallReefGeyserConfig), "CreatePrefab", Type.EmptyTypes);
            originalTypes = info == null ? null : AccessTools.PropertyGetter(info, "GeyserTypes");
            MethodInfo checkEnabled = morphPatch == null ? null : AccessTools.Method(morphPatch, "Prepare", Type.EmptyTypes);
            MethodInfo attach = morphPatch == null ? null : AccessTools.Method(morphPatch, "Postfix", new[] { typeof(GameObject) });
            MethodInfo change = morph == null ? null : AccessTools.Method(morph, "ChangeGeyserElement", new[] { typeof(GameObject), typeof(string) });
            MethodInfo toggle = morph == null ? null : AccessTools.Method(morph, "ToggleChore", Type.EmptyTypes);
            MethodInfo menu = morph == null ? null : AccessTools.Method(morph, "OnRefreshUserMenu", new[] { typeof(object) });
            selectedIndex = morph == null ? null : AccessTools.Field(morph, "_CurrentGeyserIndex");
            activeChore = morph == null ? null : AccessTools.Field(morph, "_GeyserChore");
            showMenu = morph == null ? null : AccessTools.Field(morph, "_ShowCmd");
            buttonText = morph == null ? null : AccessTools.Field(morph, "_ButtonText");
            nextGeyser = morph == null ? null : AccessTools.Method(morph, "NextGeyser", Type.EmptyTypes);
            var selectionMethods = new List<MethodInfo>();
            if (morph != null)
            {
                selectionMethods.Add(AccessTools.Method(morph, "OnSpawn", Type.EmptyTypes));
                selectionMethods.Add(nextGeyser);
                selectionMethods.Add(AccessTools.Method(morph, "UpdateButton", Type.EmptyTypes));
                selectionMethods.Add(AccessTools.Method(morph, "OnCompleteWork", new[] { typeof(WorkerBase) }));
            }
            if (create == null || originalTypes == null || checkEnabled == null || attach == null ||
                change == null || toggle == null || menu == null || selectedIndex == null || activeChore == null ||
                showMenu == null || buttonText == null ||
                selectionMethods.Count != 4 || selectionMethods.Contains(null))
                throw new InvalidOperationException(WorkshopLocalization.Text("无法挂接间歇泉类型切换接口。请检查游戏和间歇泉模组版本。", "Could not hook into geyser morphing. Check the game and mod versions."));

            readTypes = (Func<List<GeyserConfigurator.GeyserType>>)Delegate.CreateDelegate(
                typeof(Func<List<GeyserConfigurator.GeyserType>>), originalTypes);
            morphEnabled = (Func<bool>)Delegate.CreateDelegate(typeof(Func<bool>), checkEnabled);
            attachMorph = (Action<GameObject>)Delegate.CreateDelegate(typeof(Action<GameObject>), attach);

            foreach (MethodInfo method in selectionMethods)
                harmony.Patch(method, transpiler: PatchMethod("UseExpandedMorphList"));
            harmony.Patch(create, postfix: PatchMethod("AttachNativeMorph"));
            harmony.Patch(menu, prefix: PatchMethod("ShowBlockedNativeMorph"));
            harmony.Patch(toggle, prefix: PatchMethod("AllowNativeWorkOrder"));
            harmony.Patch(change, prefix: PatchMethod("TryNativeConversion"));
            installed = true;
        }

        private static HarmonyMethod PatchMethod(string name)
        {
            return new HarmonyMethod(typeof(NativeFeatureMorph), name);
        }

        private static IEnumerable<CodeInstruction> UseExpandedMorphList(IEnumerable<CodeInstruction> instructions)
        {
            MethodInfo getOptions = AccessTools.Method(typeof(NativeFeatureMorph), "GetMorphTypes");
            var code = new List<CodeInstruction>(instructions);
            int replaced = 0;
            foreach (CodeInstruction instruction in code)
            {
                if (!instruction.Calls(originalTypes))
                    continue;
                instruction.operand = getOptions;
                replaced++;
            }
            if (replaced == 0)
                throw new InvalidOperationException(WorkshopLocalization.Text("无法找到当前切换菜单的类型列表。", "Could not find the list of geyser morph targets."));
            return code;
        }

        internal static List<GeyserConfigurator.GeyserType> GetMorphTypes()
        {
            return BuildMorphTypes(readTypes(), ReservoirVariants.GetRegisteredDestinationIds(), GetTidalPrefab() != null);
        }

        // Native features have no generic geyser schedule. Keep the morph-only entries out of the
        // configured registry and let each feature's prefab own its actual simulation behavior.
        internal static List<GeyserConfigurator.GeyserType> BuildMorphTypes(
            List<GeyserConfigurator.GeyserType> configured, IEnumerable<string> reservoirIds, bool includeTidal)
        {
            var options = new List<GeyserConfigurator.GeyserType>();
            var seen = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            if (configured != null)
                foreach (GeyserConfigurator.GeyserType type in configured)
                {
                    string id = MorphLabels.Normalize(type.id);
                    if (!String.IsNullOrEmpty(id) && !IsTidalDestination(id) &&
                        !ReservoirVariants.IsReservoirId(new Tag(id)) && seen.Add(id))
                        options.Add(type);
                }

            foreach (string id in reservoirIds)
                if (seen.Add(id))
                    options.Add(new GeyserConfigurator.GeyserType { id = id, idHash = id });
            if (includeTidal)
                options.Add(new GeyserConfigurator.GeyserType { id = SmallReefGeyserConfig.ID,
                    idHash = SmallReefGeyserConfig.ID, requiredDlcIds = DlcManager.DLC5 });
            return options;
        }

        private static void AttachNativeMorph(GameObject __result)
        {
            if (__result == null || !DlcManager.IsContentSubscribed(DlcManager.DLC5_ID) || !morphEnabled())
                return;
            __result.AddOrGet<Prioritizable>();
            attachMorph(__result);
        }

        private static bool IsNativeTidalSpring(GameObject source)
        {
            return source != null && source.PrefabID() == new Tag(SmallReefGeyserConfig.ID);
        }

        private static bool IsTidalDestination(string id)
        {
            return String.Equals(id, SmallReefGeyserConfig.ID, StringComparison.OrdinalIgnoreCase);
        }

        private static GameObject GetTidalPrefab()
        {
            return IsTidalContentAvailable() ? Assets.GetPrefab(SmallReefGeyserConfig.ID) : null;
        }

        private static bool IsTidalContentAvailable()
        {
            return DlcManager.IsContentSubscribed(DlcManager.DLC5_ID) && Game.Instance != null &&
                Game.IsDlcActiveForCurrentSave(DlcManager.DLC5_ID);
        }

        private static GameObject GetDestination(string id)
        {
            string normalized = MorphLabels.Normalize(id);
            if (IsTidalDestination(normalized))
                return GetTidalPrefab();
            if (String.IsNullOrEmpty(normalized))
                return null;
            var nativeId = new Tag(normalized);
            if (ReservoirVariants.IsReservoirId(nativeId))
                return Assets.GetPrefab(nativeId);
            return Assets.GetPrefab(id == "GeyserGeneric" ? id : "GeyserGeneric_" + normalized);
        }

        private static bool HasTidalAttachment(GameObject source)
        {
            var attachment = source.GetComponent<BuildingAttachPoint>();
            if (attachment != null && attachment.points != null)
                foreach (BuildingAttachPoint.HardPoint point in attachment.points)
                    if (point.attachedBuilding != null)
                        return true;

            // An unbuilt turbine can already reserve the attachment layer without a live attachment.
            var area = source.GetComponent<OccupyArea>();
            int[] occupied = area == null ? null : area.GetOccupiedGridCells();
            if (occupied != null)
                foreach (int cell in occupied)
                    if (Grid.IsValidCell(cell) && Grid.Objects[cell, (int)ObjectLayer.AttachableBuilding] != null)
                        return true;
            return false;
        }

        private static bool IsReservoirSource(GameObject source)
        {
            return source != null && ReservoirVariants.IsReservoirId(source.PrefabID());
        }

        private static bool NeedsNativeConversion(GameObject source, string destination)
        {
            if (IsNativeTidalSpring(source) || IsReservoirSource(source))
                return true;
            string id = MorphLabels.Normalize(destination);
            return IsTidalDestination(id) || (!String.IsNullOrEmpty(id) && ReservoirVariants.IsReservoirId(new Tag(id)));
        }

        private static string GetNativeBlockReason(GameObject source, GameObject target)
        {
            if (!morphEnabled())
                return WorkshopLocalization.Text("请先启用间歇泉类型切换。", "Enable geyser morphing first.");
            if (IsReservoirSource(source))
            {
                string reason = ReservoirVariants.GetSourceBlockReason(source);
                if (reason != null)
                    return reason;
            }
            if (IsNativeTidalSpring(source))
            {
                if (HasTidalAttachment(source))
                    return WorkshopLocalization.Text("请先拆除潮汐发电机或取消它的建造蓝图。", "Deconstruct the Tidal Generator or cancel its construction first.");
                var storage = source.GetComponent<Storage>();
                if (storage == null || storage.MassStored() > 0f)
                    return WorkshopLocalization.Text("潮汐泉仍储有液体，等排空后才能转换。", "Wait for the Tidal Spring to empty before morphing it.");
            }
            if (target == null)
                return WorkshopLocalization.Text("当前游戏内容没有这个转换目标。", "This morph target is unavailable with the current game content.");
            if (source != null && source.PrefabID() == target.PrefabID())
                return WorkshopLocalization.Text("已经是这个类型。", "This is already the selected type.");
            return OilReservoirMorph.GetDestinationBlockReason(source, target);
        }

        private static string GetSelectedId(Component morph)
        {
            int index = (int)selectedIndex.GetValue(morph);
            List<GeyserConfigurator.GeyserType> types = GetMorphTypes();
            return index >= 0 && index < types.Count ? types[index].id : null;
        }

        private static bool ShowBlockedNativeMorph(Component __instance)
        {
            if (!(bool)showMenu.GetValue(__instance) || activeChore.GetValue(__instance) != null)
                return true;
            GameObject source = __instance.gameObject;
            string id = GetSelectedId(__instance);
            if (!NeedsNativeConversion(source, id))
                return true;
            string reason = GetNativeBlockReason(source, GetDestination(id));
            if (reason == null)
                return true;

            UserMenu menu = Game.Instance.userMenu;
            menu.AddButton(source, new KIconButtonMenu.ButtonInfo("action_morph_geyser",
                WorkshopLocalization.Text("变形间歇泉至", "Morph Geyser Into"), null, global::Action.NumActions,
                tooltipText: reason, is_interactable: false), 1f);
            var choose = (System.Action)Delegate.CreateDelegate(typeof(System.Action), __instance, nextGeyser);
            menu.AddButton(source, new KIconButtonMenu.ButtonInfo("action_morph_type",
                (string)buttonText.GetValue(__instance), choose, global::Action.NumActions,
                tooltipText: WorkshopLocalization.Text("切换变形目标", "Choose the next morph target")), 2f);
            return false;
        }

        private static bool AllowNativeWorkOrder(Component __instance)
        {
            // Always retain the upstream cancel path, even if conditions changed while a duplicant was working.
            if (activeChore.GetValue(__instance) != null)
                return true;
            GameObject source = __instance.gameObject;
            string id = GetSelectedId(__instance);
            if (!NeedsNativeConversion(source, id))
                return true;
            string reason = GetNativeBlockReason(source, GetDestination(id));
            if (reason == null)
                return true;
            ShowMessage(source, reason);
            return false;
        }

        private static bool TryNativeConversion(GameObject __0, string __1, ref bool __result)
        {
            if (!NeedsNativeConversion(__0, __1))
                return true;
            GameObject target = GetDestination(__1);
            string reason = GetNativeBlockReason(__0, target);
            __result = reason == null && OilReservoirMorph.TryReplaceSource(__0, target);
            if (!__result)
                ShowMessage(__0, reason ?? WorkshopLocalization.Text("地质特征转换未完成。", "The geological feature could not be morphed."));
            return false;
        }

        private static void ShowMessage(GameObject source, string reason)
        {
            if (source != null && PopFXManager.Instance != null)
                PopFXManager.Instance.SpawnFX(PopFXManager.Instance.sprite_Resource, reason, source.transform, 2.5f);
        }
    }
}
