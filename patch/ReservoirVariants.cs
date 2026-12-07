using System;
using System.Collections.Generic;
using System.Reflection;
using System.Runtime.CompilerServices;
using HarmonyLib;
using UnityEngine;

namespace CustomizeGeyserPortable
{
    public static class ReservoirVariants
    {
        private static readonly Tag CapTag = new Tag(OilWellCapConfig.ID);
        private static readonly Tag StockTag = new Tag(OilWellConfig.ID);
        private static readonly Reservoir[] Types =
        {
            new Reservoir("OniReservoirPetroleum", "储石油石", SimHashes.Petroleum, 348.15f, SimHashes.Methane, 573.15f),
            new Reservoir("OniReservoirMagma", "储岩浆石", SimHashes.Magma, 2000f, SimHashes.CarbonDioxide, 293.15f),
            new Reservoir("OniReservoirMoltenCopper", "储熔融铜石", SimHashes.MoltenCopper, 2500f, SimHashes.ChlorineGas, 293.15f),
            new Reservoir("OniReservoirMoltenIron", "储熔融铁石", SimHashes.MoltenIron, 2800f, SimHashes.Hydrogen, 293.15f),
            new Reservoir("OniReservoirWater", "储清水石", SimHashes.Water, 293.15f, SimHashes.Oxygen, 293.15f),
            new Reservoir("OniReservoirPollutedWater", "储污水石", SimHashes.DirtyWater, 293.15f, SimHashes.ContaminatedOxygen, 293.15f),
            new Reservoir("OniReservoirBrine", "储浓盐水石", SimHashes.Brine, 293.15f, SimHashes.ChlorineGas, 293.15f),
            new Reservoir("OniReservoirHydrogen", "储氢气石", SimHashes.Water, 293.15f, SimHashes.Hydrogen, 293.15f),
            new Reservoir("OniReservoirCarbonDioxide", "储二氧化碳石", SimHashes.Water, 293.15f, SimHashes.CarbonDioxide, 293.15f),
            new Reservoir("OniReservoirOxygen", "储氧气石", SimHashes.Water, 293.15f, SimHashes.Oxygen, 293.15f),
        };
        private static readonly Dictionary<Tag, Reservoir> ByTag = BuildLookup();
        private static readonly ConditionalWeakTable<ElementConverter, CapBinding> Bindings =
            new ConditionalWeakTable<ElementConverter, CapBinding>();
        private static bool installed;

        public static void Install(Harmony harmony)
        {
            if (installed)
                return;

            var load = AccessTools.DeclaredMethod(typeof(EntityConfigManager), "LoadGeneratedEntities", new[] { typeof(List<Type>) });
            var stock = AccessTools.DeclaredMethod(typeof(OilWellConfig), "CreatePrefab", Type.EmptyTypes);
            var converterSpawn = AccessTools.DeclaredMethod(typeof(ElementConverter), "OnSpawn", Type.EmptyTypes);
            var convert = AccessTools.DeclaredMethod(typeof(ElementConverter), "ConvertMass", Type.EmptyTypes);
            var capSpawn = AccessTools.DeclaredMethod(typeof(OilWellCap), "OnSpawn", Type.EmptyTypes);
            var register = AccessTools.DeclaredMethod(typeof(AttachableBuilding), "RegisterWithAttachPoint", new[] { typeof(bool) });
            var pressureAdd = AccessTools.DeclaredMethod(typeof(OilWellCap), "AddGasPressure", new[] { typeof(float) });
            var pressureRelease = AccessTools.DeclaredMethod(typeof(OilWellCap), "ReleaseGasPressure", new[] { typeof(float) });
            if (load == null || stock == null || converterSpawn == null || convert == null || capSpawn == null ||
                register == null || pressureAdd == null || pressureRelease == null)
            {
                UnityEngine.Debug.LogWarning(WorkshopLocalization.Text("[CustomizeGeyserPortable] 储液石暂不可用：未找到匹配的原版油井接口。", "[CustomizeGeyserPortable] Resource reservoirs are unavailable. The compatible Oil Well interface could not be found."));
                return;
            }

            harmony.Patch(converterSpawn, prefix: Hook("BeforeConverterSpawn"));
            harmony.Patch(convert, prefix: Hook("BeforeConversion"));
            harmony.Patch(capSpawn, prefix: Hook("BeforeCapUsesPressure"));
            harmony.Patch(pressureAdd, prefix: Hook("BeforePressureChange"));
            harmony.Patch(pressureRelease, prefix: Hook("BeforePressureChange"));
            harmony.Patch(register, postfix: Hook("AfterAttachment"));
            harmony.Patch(stock, postfix: Hook("AddMenuToStock"));
            harmony.Patch(load, prefix: Hook("IncludeReservoirConfig"));
            for (int index = 0; index < SelectionCount; index++)
                MorphLabels.Register(GetDestinationId(index), GetChineseName(index));
            installed = true;
        }

        private static HarmonyMethod Hook(string name)
        {
            return new HarmonyMethod(AccessTools.DeclaredMethod(typeof(ReservoirVariants), name));
        }

        private static void IncludeReservoirConfig(List<Type> __0)
        {
            if (!__0.Contains(typeof(ReservoirVariantConfig)))
                __0.Add(typeof(ReservoirVariantConfig));
        }

        private static void AddMenuToStock(GameObject __result)
        {
            if (__result != null)
                __result.AddOrGet<ReservoirVariantMenu>();
        }

        private static void BeforeConverterSpawn(ElementConverter __instance)
        {
            if (__instance.gameObject.PrefabID() == CapTag)
                TrackCap(__instance.GetComponent<OilWellCap>(), __instance);
        }

        private static bool BeforeConversion(ElementConverter __instance)
        {
            CapBinding binding;
            if (!Bindings.TryGetValue(__instance, out binding))
                return true;
            if (!binding.Resolved)
                BindRecipe(__instance, binding);
            return !binding.VariantDetected || binding.Resolved;
        }

        private static void BeforeCapUsesPressure(OilWellCap __instance)
        {
            TrackCap(__instance, __instance.GetComponent<ElementConverter>());
        }

        private static bool BeforePressureChange(OilWellCap __instance)
        {
            CapBinding binding = TrackCap(__instance, __instance.GetComponent<ElementConverter>());
            return binding == null || !binding.VariantDetected || binding.Resolved;
        }

        private static void AfterAttachment(AttachableBuilding __instance, bool __0)
        {
            if (__0 && __instance.gameObject.PrefabID() == CapTag)
                TrackCap(__instance.GetComponent<OilWellCap>(), __instance.GetComponent<ElementConverter>());
        }

        private static CapBinding TrackCap(OilWellCap cap, ElementConverter converter)
        {
            if (cap == null || converter == null)
                return null;
            CapBinding binding;
            if (!Bindings.TryGetValue(converter, out binding))
            {
                binding = new CapBinding(cap);
                Bindings.Add(converter, binding);
            }
            if (!binding.Resolved)
                BindRecipe(converter, binding);
            return binding;
        }

        private static void BindRecipe(ElementConverter converter, CapBinding binding)
        {
            var building = binding.Cap.GetComponent<Building>();
            if (building == null || building.Def == null || building.Def.AttachmentSlotTag != GameTags.OilWell)
                return;
            int origin = Grid.PosToCell(building);
            if (!Grid.IsValidCell(origin))
                return;
            int attachedCell = Grid.OffsetCell(origin, building.Def.attachablePosition);
            if (!Grid.IsValidCell(attachedCell) || Grid.WorldIdx[origin] != Grid.WorldIdx[attachedCell])
                return;
            GameObject source = Grid.Objects[attachedCell, (int)ObjectLayer.Building];
            if (source == null)
                return;

            Tag sourceTag = source.PrefabID();
            if (sourceTag == StockTag)
            {
                binding.Resolved = true;
                return;
            }
            Reservoir resource;
            if (!ByTag.TryGetValue(sourceTag, out resource))
                return;
            BuildingAttachPoint hardpoint = source.GetComponent<BuildingAttachPoint>();
            if (hardpoint == null || !hardpoint.AcceptsAttachment(GameTags.OilWell, attachedCell))
                return;
            binding.VariantDetected = true;

            // Locate the original non-stored ground output and retain its native discharge offsets,
            // mass rate, accumulator, and disease settings on this cap only.
            ElementConverter.OutputElement[] outputs = converter.outputElements;
            if (outputs == null)
                return;
            int index = Array.FindIndex(outputs, output => output.elementHash == SimHashes.CrudeOil && !output.storeOutput);
            float liquidTemperature;
            float gasTemperature;
            if (index < 0 || !TryPhaseTemperature(resource.Liquid, resource.LiquidTemperature, true, out liquidTemperature) ||
                !TryPhaseTemperature(resource.Gas, resource.GasTemperature, false, out gasTemperature))
                return;

            var fresh = (ElementConverter.OutputElement[])outputs.Clone();
            fresh[index].elementHash = resource.Liquid;
            fresh[index].minOutputTemperature = liquidTemperature;
            fresh[index].useEntityTemperature = false;
            converter.outputElements = fresh;
            binding.Cap.gasElement = resource.Gas;
            binding.Cap.gasTemperature = gasTemperature;
            binding.Resolved = true;
        }

        private static bool TryPhaseTemperature(SimHashes hash, float preferred, bool liquid, out float temperature)
        {
            temperature = preferred;
            Element element = ElementLoader.FindElementByHash(hash);
            if (element == null || (liquid ? !element.IsLiquid : !element.IsGas))
                return false;
            if (element.lowTemp > 0f && !Single.IsInfinity(element.lowTemp))
                temperature = Mathf.Max(temperature, element.lowTemp + 2f);
            if (element.highTemp > 0f && !Single.IsInfinity(element.highTemp))
                temperature = Mathf.Min(temperature, element.highTemp - 2f);
            return temperature > element.lowTemp &&
                (!(element.highTemp > 0f) || temperature < element.highTemp);
        }

        public static string SelectGeneratedVariant(string prefabId, int seed, int x, int y)
        {
            if (!String.Equals(prefabId, OilWellConfig.ID, StringComparison.Ordinal))
                return prefabId;
            uint hash = unchecked((uint)seed ^ (uint)x * 0x9E3779B9u ^ (uint)y * 0x85EBCA6Bu);
            hash ^= hash >> 16;
            hash = unchecked(hash * 0x7FEB352Du);
            hash ^= hash >> 15;
            int index = (int)(hash % (uint)(Types.Length + 1));
            return index < Types.Length ? Types[index].PrefabId : prefabId;
        }

        internal static int SelectionCount { get { return Types.Length + 1; } }

        internal static string GetDestinationId(int index)
        {
            return index < Types.Length ? Types[index].PrefabId : OilWellConfig.ID;
        }

        internal static GameObject GetDestination(int index)
        {
            return Assets.GetPrefab(GetDestinationId(index));
        }

        internal static string GetDestinationName(int index)
        {
            string chinese = GetChineseName(index);
            return WorkshopLocalization.IsChinese ? chinese :
                WorkshopLocalization.EnglishName(GetDestinationId(index), chinese);
        }

        private static string GetChineseName(int index)
        {
            return index < Types.Length ? Types[index].Name : "原版储油石";
        }

        internal static bool IsReservoirId(Tag id)
        {
            return id == StockTag || ByTag.ContainsKey(id);
        }

        internal static IEnumerable<string> GetRegisteredDestinationIds()
        {
            for (int index = 0; index < SelectionCount; index++)
                if (GetDestination(index) != null)
                    yield return GetDestinationId(index);
        }

        internal static string GetSourceBlockReason(GameObject source)
        {
            BuildingAttachPoint hardpoint = source.GetComponent<BuildingAttachPoint>();
            if (hardpoint == null || hardpoint.points == null || hardpoint.points.Length == 0)
                return WorkshopLocalization.Text("这座储层的连接点不可用。", "This reservoir's attachment point is unavailable.");
            foreach (BuildingAttachPoint.HardPoint point in hardpoint.points)
                if (point.attachedBuilding != null)
                    return WorkshopLocalization.Text("先拆除油井盖或取消其施工蓝图。", "Deconstruct the Oil Well or cancel its construction first.");
            var occupy = source.GetComponent<OccupyArea>();
            int[] occupied = occupy == null ? null : occupy.GetOccupiedGridCells();
            if (occupied == null || occupied.Length == 0)
                return WorkshopLocalization.Text("这座储层的占地不可用。", "The reservoir's footprint is unavailable.");
            foreach (int cell in occupied)
                if (Grid.IsValidCell(cell) && Grid.Objects[cell, (int)ObjectLayer.AttachableBuilding] != null)
                    return WorkshopLocalization.Text("先拆除油井盖或取消其施工蓝图。", "Deconstruct the Oil Well or cancel its construction first.");
            return null;
        }

        internal static string GetSwitchBlockReason(GameObject source, GameObject target)
        {
            if (target != null && target.PrefabID() == source.PrefabID())
                return WorkshopLocalization.Text("这座储层已经是该类型。", "This reservoir is already the selected type.");
            return GetSourceBlockReason(source) ?? OilReservoirMorph.GetDestinationBlockReason(source, target);
        }

        private static Dictionary<Tag, Reservoir> BuildLookup()
        {
            var result = new Dictionary<Tag, Reservoir>();
            foreach (Reservoir resource in Types)
                result.Add(new Tag(resource.PrefabId), resource);
            return result;
        }

        public sealed class ReservoirVariantConfig : IMultiEntityConfig
        {
            public List<GameObject> CreatePrefabs()
            {
                var prefabs = new List<GameObject>(Types.Length);
                foreach (Reservoir resource in Types)
                {
                    string description = WorkshopLocalization.Text("可搭建原版油井盖抽取。抽取时，液体从井口排到地面，压力气体由油井盖释放。", "Build an Oil Well to extract resources. The liquid pours onto the ground and the Oil Well releases the pressure gas.");
                    string name = WorkshopLocalization.IsChinese ? resource.Name : WorkshopLocalization.EnglishName(resource.PrefabId, resource.Name);
                    Strings.Add(new[] {
                        "STRINGS.CREATURES.SPECIES." + resource.PrefabId.ToUpperInvariant() + ".NAME", name
                    });
                    GameObject entity = EntityTemplates.CreatePlacedEntity(resource.PrefabId, name, description,
                        2000f, Assets.GetAnim("geyser_side_oil_kanim"), "off", Grid.SceneLayer.BuildingBack, 4, 2,
                        TUNING.BUILDINGS.DECOR.BONUS.TIER1, TUNING.NOISE_POLLUTION.NOISY.TIER5,
                        SimHashes.Creature, null, 293f);
                    entity.GetComponent<OccupyArea>().objectLayers = new[] { ObjectLayer.Building };
                    PrimaryElement material = entity.GetComponent<PrimaryElement>();
                    material.SetElement(SimHashes.SedimentaryRock, true);
                    material.Temperature = 372.15f;
                    entity.AddOrGet<BuildingAttachPoint>().points = new[] {
                        new BuildingAttachPoint.HardPoint(new CellOffset(0, 0), GameTags.OilWell, null)
                    };
                    OilReservoirMorph.AddMorphToOilWell(entity);
                    entity.AddOrGet<ReservoirVariantMenu>();
                    prefabs.Add(entity);
                }
                return prefabs;
            }

            public void OnPrefabInit(GameObject instance) { }
            public void OnSpawn(GameObject instance) { }
        }

        private sealed class CapBinding
        {
            internal readonly OilWellCap Cap;
            internal bool Resolved;
            internal bool VariantDetected;

            internal CapBinding(OilWellCap cap) { Cap = cap; }
        }

        private sealed class Reservoir
        {
            internal readonly string PrefabId;
            internal readonly string Name;
            internal readonly SimHashes Liquid;
            internal readonly float LiquidTemperature;
            internal readonly SimHashes Gas;
            internal readonly float GasTemperature;

            internal Reservoir(string prefabId, string name, SimHashes liquid, float liquidTemperature,
                SimHashes gas, float gasTemperature)
            {
                PrefabId = prefabId;
                Name = name;
                Liquid = liquid;
                LiquidTemperature = liquidTemperature;
                Gas = gas;
                GasTemperature = gasTemperature;
            }
        }
    }

    public sealed class ReservoirVariantMenu : KMonoBehaviour
    {
        private int index;

        protected override void OnPrefabInit()
        {
            base.OnPrefabInit();
            Subscribe((int)GameHashes.RefreshUserMenu, RefreshMenu);
        }

        private void RefreshMenu(object ignored)
        {
            if (!OilReservoirMorph.MorphIsEnabled())
                return;

            GameObject destination = ReservoirVariants.GetDestination(index);
            string block = ReservoirVariants.GetSwitchBlockReason(gameObject, destination);
            string name = ReservoirVariants.GetDestinationName(index);
            Game.Instance.userMenu.AddButton(gameObject, new KIconButtonMenu.ButtonInfo("action_morph_type",
                WorkshopLocalization.Text("储层类型 · ", "Reservoir Type · ") + name, Next, global::Action.NumActions, tooltipText: WorkshopLocalization.Text("选择使用原版油井盖抽取的储层类型", "Choose a reservoir type that can be extracted with an Oil Well")), 3f);
            Game.Instance.userMenu.AddButton(gameObject, new KIconButtonMenu.ButtonInfo("action_morph_geyser",
                WorkshopLocalization.Text("切换储层", "Morph Reservoir"), Replace, global::Action.NumActions, tooltipText: block ?? WorkshopLocalization.Text("确认转换这座储层。", "Confirm this reservoir morph."),
                is_interactable: block == null), 4f);
        }

        private void Next()
        {
            index = (index + 1) % ReservoirVariants.SelectionCount;
            Game.Instance.userMenu.Refresh(gameObject);
        }

        private void Replace()
        {
            if (!OilReservoirMorph.MorphIsEnabled())
                return;
            GameObject destination = ReservoirVariants.GetDestination(index);
            if (ReservoirVariants.GetSwitchBlockReason(gameObject, destination) == null)
                OilReservoirMorph.TryReplaceSource(gameObject, destination);
        }
    }
}
