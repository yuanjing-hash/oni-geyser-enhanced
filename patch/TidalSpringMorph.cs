using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using UnityEngine;

namespace CustomizeGeyserPortable
{
    public static class TidalSpringMorph
    {
        private static MethodInfo originalTypes;
        private static Func<List<GeyserConfigurator.GeyserType>> readTypes;
        private static Func<bool> morphEnabled;
        private static Action<GameObject> attachMorph;
        private static FieldInfo selectedIndex;
        private static FieldInfo activeChore;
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
            selectedIndex = morph == null ? null : AccessTools.Field(morph, "_CurrentGeyserIndex");
            activeChore = morph == null ? null : AccessTools.Field(morph, "_GeyserChore");
            var selectionMethods = new List<MethodInfo>();
            if (morph != null)
            {
                selectionMethods.Add(AccessTools.Method(morph, "OnSpawn", Type.EmptyTypes));
                selectionMethods.Add(AccessTools.Method(morph, "NextGeyser", Type.EmptyTypes));
                selectionMethods.Add(AccessTools.Method(morph, "UpdateButton", Type.EmptyTypes));
                selectionMethods.Add(AccessTools.Method(morph, "OnCompleteWork", new[] { typeof(WorkerBase) }));
            }
            if (create == null || originalTypes == null || checkEnabled == null || attach == null ||
                change == null || toggle == null || selectedIndex == null || activeChore == null ||
                selectionMethods.Count != 4 || selectionMethods.Contains(null))
                throw new InvalidOperationException("潮汐泉无法挂接已知的类型切换接口。请检查游戏和间歇泉模组版本。");

            readTypes = (Func<List<GeyserConfigurator.GeyserType>>)Delegate.CreateDelegate(
                typeof(Func<List<GeyserConfigurator.GeyserType>>), originalTypes);
            morphEnabled = (Func<bool>)Delegate.CreateDelegate(typeof(Func<bool>), checkEnabled);
            attachMorph = (Action<GameObject>)Delegate.CreateDelegate(typeof(Action<GameObject>), attach);

            foreach (MethodInfo method in selectionMethods)
                harmony.Patch(method, transpiler: PatchMethod("UseExpandedMorphList"));
            harmony.Patch(create, postfix: PatchMethod("AttachNativeMorph"));
            harmony.Patch(toggle, prefix: PatchMethod("AllowTidalWorkOrder"));
            harmony.Patch(change, prefix: PatchMethod("TryTidalConversion"));
            installed = true;
        }

        private static HarmonyMethod PatchMethod(string name)
        {
            return new HarmonyMethod(typeof(TidalSpringMorph), name);
        }

        private static IEnumerable<CodeInstruction> UseExpandedMorphList(IEnumerable<CodeInstruction> instructions)
        {
            MethodInfo getOptions = AccessTools.Method(typeof(TidalSpringMorph), "GetMorphTypes");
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
                throw new InvalidOperationException("潮汐泉无法找到当前切换菜单的类型列表。");
            return code;
        }

        internal static List<GeyserConfigurator.GeyserType> GetMorphTypes()
        {
            List<GeyserConfigurator.GeyserType> types = readTypes();
            if (types == null || !IsTidalContentAvailable())
                return types;
            HashedString tide = SmallReefGeyserConfig.ID;
            if (types.Exists(type => type.idHash == tide))
                return types;

            // This entry has no ordinary geyser prefab or calendar. Only the morph UI receives it.
            return new List<GeyserConfigurator.GeyserType>(types) {
                new GeyserConfigurator.GeyserType { id = SmallReefGeyserConfig.ID, idHash = tide,
                    requiredDlcIds = DlcManager.DLC5 }
            };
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

        internal static bool IsTidalDestination(string id)
        {
            return id == SmallReefGeyserConfig.ID || id == "GeyserGeneric_" + SmallReefGeyserConfig.ID;
        }

        internal static GameObject GetTidalPrefab()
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
            if (IsTidalDestination(id))
                return GetTidalPrefab();
            if (String.IsNullOrEmpty(id))
                return null;
            return Assets.GetPrefab(id.StartsWith("GeyserGeneric", StringComparison.Ordinal) ? id : "GeyserGeneric_" + id);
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

        private static string GetTidalBlockReason(GameObject source, GameObject target)
        {
            if (IsNativeTidalSpring(source))
            {
                if (HasTidalAttachment(source))
                    return "请先拆除潮汐发电机或取消它的建造蓝图。";
                var storage = source.GetComponent<Storage>();
                if (storage == null || storage.MassStored() > 0f)
                    return "潮汐泉仍储有液体，等排空后才能转换。";
                if (IsNativeTidalSpring(target))
                    return "已经是原版潮汐泉。";
            }
            if (target == null)
                return "当前游戏内容没有这个转换目标。";
            return OilReservoirMorph.GetDestinationBlockReason(source, target);
        }

        private static bool AllowTidalWorkOrder(Component __instance)
        {
            // Always retain the upstream cancel path, even if conditions changed while a duplicant was working.
            if (activeChore.GetValue(__instance) != null)
                return true;
            GameObject source = __instance.gameObject;
            int index = (int)selectedIndex.GetValue(__instance);
            List<GeyserConfigurator.GeyserType> types = GetMorphTypes();
            string id = types != null && index >= 0 && index < types.Count ? types[index].id : null;
            if (!IsNativeTidalSpring(source) && !IsTidalDestination(id))
                return true;
            string reason = GetTidalBlockReason(source, GetDestination(id));
            if (reason == null)
                return true;
            ShowMessage(source, reason);
            return false;
        }

        private static bool TryTidalConversion(GameObject __0, string __1, ref bool __result)
        {
            if (!IsNativeTidalSpring(__0) && !IsTidalDestination(__1))
                return true;
            GameObject target = GetDestination(__1);
            string reason = GetTidalBlockReason(__0, target);
            __result = reason == null && OilReservoirMorph.TryReplaceSource(__0, target);
            if (!__result)
                ShowMessage(__0, reason ?? "潮汐泉转换未完成。");
            return false;
        }

        private static void ShowMessage(GameObject source, string reason)
        {
            if (source != null && PopFXManager.Instance != null)
                PopFXManager.Instance.SpawnFX(PopFXManager.Instance.sprite_Resource, reason, source.transform, 2.5f);
        }
    }
}
