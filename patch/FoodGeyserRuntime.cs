using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using UnityEngine;

namespace CustomizeGeyserPortable
{
    public static class FoodGeyserRuntime
    {
        private static readonly Dictionary<HashedString, Tag> Ingredients = new Dictionary<HashedString, Tag>
        {
            { "sleet_wheat_geyser", ColdWheatConfig.SEED_ID },
            { "pincha_pepper_geyser", SpiceNutConfig.ID },
            { "mushroom_geyser", MushroomConfig.ID }
        };

        private static Action<ElementEmitter> signalBlocked;
        private static Action<ElementEmitter> signalUnblocked;
        private static FieldInfo randomTypes;
        private static FieldInfo randomWeights;
        private static bool installed;

        public static void Install(Harmony harmony)
        {
            if (installed)
                return;

            Type emitterType = typeof(ElementEmitter);
            Type highlander = AccessTools.TypeByName("CustomizeGeyser.GeyserHighlander");
            Type randomizer = AccessTools.TypeByName("CustomizeGeyser.RandomizerTable");
            MethodInfo blocked = AccessTools.Method(emitterType, "OnEmitterBlocked", Type.EmptyTypes);
            MethodInfo unblocked = AccessTools.Method(emitterType, "OnEmitterUnblocked", Type.EmptyTypes);
            MethodInfo create = AccessTools.Method(typeof(GeyserGenericConfig), "CreateGeyser", new[] {
                typeof(string), typeof(string), typeof(int), typeof(int), typeof(string), typeof(string),
                typeof(HashedString), typeof(float), typeof(string[]), typeof(string[])
            });
            MethodInfo register = AccessTools.Method(typeof(SimComponent), "SimRegister", Type.EmptyTypes);
            MethodInfo forceEmit = AccessTools.Method(emitterType, "ForceEmit");
            MethodInfo describe = AccessTools.Method(typeof(Geyser), "CollectDescriptors");
            MethodInfo highlanderInit = highlander == null ? null : AccessTools.Method(highlander, "PrefabInitIndividualGeyser");
            randomTypes = randomizer == null ? null : AccessTools.Field(randomizer, "Geysers");
            randomWeights = randomizer == null ? null : AccessTools.Field(randomizer, "Weights");
            if (create == null || register == null || forceEmit == null || blocked == null || unblocked == null ||
                describe == null || highlanderInit == null || randomTypes == null || randomWeights == null ||
                randomTypes.FieldType != typeof(HashedString[]) || randomWeights.FieldType != typeof(int[]))
                throw new InvalidOperationException(WorkshopLocalization.Text("食材泉无法挂接已知的间歇泉接口。请检查游戏版本。", "Food geysers could not hook into the geyser interface. Check the game version."));

            signalBlocked = (Action<ElementEmitter>)Delegate.CreateDelegate(typeof(Action<ElementEmitter>), blocked);
            signalUnblocked = (Action<ElementEmitter>)Delegate.CreateDelegate(typeof(Action<ElementEmitter>), unblocked);
            harmony.Patch(create, postfix: PatchMethod("AttachFoodOutput"));
            harmony.Patch(register, prefix: PatchMethod("AllowNativeRegistration"));
            harmony.Patch(forceEmit, prefix: PatchMethod("AllowNativeForceEmit"));
            harmony.Patch(describe, prefix: PatchMethod("RememberDescriptorIndex"), postfix: PatchMethod("DescribeFoodOutput"));
            harmony.Patch(highlanderInit, prefix: PatchMethod("AllowHighlanderReplacement"));
            installed = true;
        }

        private static HarmonyMethod PatchMethod(string name)
        {
            return new HarmonyMethod(typeof(FoodGeyserRuntime), name);
        }

        private static void AttachFoodOutput(HashedString presetType, GameObject __result)
        {
            if (Ingredients.ContainsKey(presetType))
                __result.AddOrGet<FoodGeyserOutput>();
        }

        private static bool AllowNativeRegistration(SimComponent __instance)
        {
            var emitter = __instance as ElementEmitter;
            // Return before native code allocates a callback or creates a raw substance emitter.
            return emitter == null || AllowNativeForceEmit(emitter);
        }

        private static bool AllowNativeForceEmit(ElementEmitter __instance)
        {
            var marker = __instance.GetComponent<FoodGeyserOutput>();
            return marker == null || !ReferenceEquals(__instance, marker.GetComponent<ElementEmitter>());
        }

        private static bool AllowHighlanderReplacement(GameObject __0)
        {
            if (__0 == null || __0.GetComponent<FoodGeyserOutput>() == null)
                return true;
            var configurator = __0.GetComponent<GeyserConfigurator>();
            if (configurator == null)
                return true;
            var types = (HashedString[])randomTypes.GetValue(null);
            var weights = (int[])randomWeights.GetValue(null);
            return HasRemainingMapWeight(configurator.presetType, types, weights);
        }

        // A positive quota can still be counted normally. Zero or exhausted weights must not
        // let the retroactive mode turn a manually morphed or saved food source into a generic one.
        internal static bool HasRemainingMapWeight(HashedString type, HashedString[] types, int[] weights)
        {
            if (types == null || weights == null)
                return false;
            int index = Array.IndexOf(types, type);
            return index >= 0 && index < weights.Length && weights[index] > 0;
        }

        internal static GameObject GetIngredient(HashedString type)
        {
            Tag ingredient;
            return Ingredients.TryGetValue(type, out ingredient) ? Assets.GetPrefab(ingredient) : null;
        }

        internal static void SetOutletBlocked(ElementEmitter emitter, bool blocked)
        {
            if (emitter.isEmitterBlocked == blocked)
                return;
            if (blocked)
                signalBlocked(emitter);
            else
                signalUnblocked(emitter);
        }

        private static void RememberDescriptorIndex(List<Descriptor> descriptors, out int __state)
        {
            __state = descriptors.Count;
        }

        private static void DescribeFoodOutput(Geyser __instance, List<Descriptor> descriptors, int __state)
        {
            if (__instance.configuration == null || __state >= descriptors.Count)
                return;
            var ingredient = GetIngredient(__instance.configuration.typeId);
            if (ingredient == null)
                return;
            var primary = ingredient.GetComponent<PrimaryElement>();
            var emitter = __instance.GetComponent<ElementEmitter>();
            if (primary == null || emitter == null)
                return;

            string name = ingredient.GetProperName();
            string rate = GameUtil.GetFormattedMass(emitter.outputElement.massGenerationRate, GameUtil.TimeSlice.PerSecond);
            string temperature = GameUtil.GetFormattedTemperature(primary.InternalTemperature);
            string output = String.Format(WorkshopLocalization.Text("{0}：{1}，{2}", "{0}: {1}, {2}"),
                name, rate, temperature);
            descriptors[__state] = new Descriptor(output,
                String.Format(WorkshopLocalization.Text("喷发时产出可正常储存和烹饪的{0}。食材沿用游戏原有的初始温度和保鲜规则。",
                    "Produces {0} that can be stored or cooked. The food follows the game's normal starting temperature and freshness rules."), name),
                Descriptor.DescriptorType.Effect, false);
        }
    }

    public sealed class FoodGeyserOutput : KMonoBehaviour, ISim200ms
    {
        private const int MaxUnitsPerBatch = 20;

        private Geyser geyser;
        private ElementEmitter emitter;
        private GameObject ingredient;
        private PrimaryElement ingredientElement;
        private double carryUnits;

        protected override void OnSpawn()
        {
            base.OnSpawn();
            geyser = GetComponent<Geyser>();
            emitter = GetComponent<ElementEmitter>();
        }

        public void Sim200ms(float dt)
        {
            if (geyser == null || emitter == null || !emitter.IsSimActive)
                return;
            var state = geyser.smi;
            if (state == null || !state.IsRunning() || !state.IsInsideState(state.sm.erupt))
                return;

            int root = Grid.PosToCell(geyser);
            int outlet = Grid.IsValidCell(root) ? Grid.OffsetCell(root, geyser.outputOffset.x, geyser.outputOffset.y) : Grid.InvalidCell;
            bool blocked = !Grid.IsValidCell(outlet) || Grid.WorldIdx[root] != Grid.WorldIdx[outlet] ||
                Grid.Solid[outlet] || Grid.Mass[outlet] >= emitter.maxPressure;
            FoodGeyserRuntime.SetOutletBlocked(emitter, blocked);
            if (blocked || !state.IsInsideState(state.sm.erupt.erupting) || !ResolveIngredient())
                return;

            int units = GetBatchSize(ref carryUnits, emitter.outputElement.massGenerationRate, dt,
                ingredientElement.MassPerUnit);
            if (units == 0)
                return;

            float temperature = ingredientElement.InternalTemperature;
            if (float.IsNaN(temperature) || float.IsInfinity(temperature) || temperature <= 0f)
                return;

            var food = GameUtil.KInstantiate(ingredient, Grid.CellToPosCCC(outlet, Grid.SceneLayer.Front),
                Grid.SceneLayer.Front, (string)null);
            var primary = food.GetComponent<PrimaryElement>();
            primary.Units = units;
            primary.InternalTemperature = temperature;
            food.SetActive(true);
        }

        private bool ResolveIngredient()
        {
            if (ingredient != null)
                return ingredientElement != null;
            if (geyser.configuration == null)
                return false;
            ingredient = FoodGeyserRuntime.GetIngredient(geyser.configuration.typeId);
            // Some real recipe inputs (including Pincha Peppernuts) are not directly edible.
            if (ingredient == null || ingredient.GetComponent<Pickupable>() == null)
                return false;
            var prefab = ingredient.GetComponent<KPrefabID>();
            if (ingredient.GetComponent<Edible>() == null && (prefab == null || !prefab.HasTag(GameTags.CookingIngredient)))
                return false;
            ingredientElement = ingredient.GetComponent<PrimaryElement>();
            return ingredientElement != null;
        }

        internal static int GetBatchSize(ref double carryUnits, float kgPerSecond, float deltaTime, float unitMass)
        {
            if (float.IsNaN(kgPerSecond) || float.IsInfinity(kgPerSecond) || kgPerSecond <= 0f ||
                float.IsNaN(deltaTime) || float.IsInfinity(deltaTime) || deltaTime <= 0f ||
                float.IsNaN(unitMass) || float.IsInfinity(unitMass) || unitMass <= 0f)
                return 0;

            double units = Math.Min((double)kgPerSecond * deltaTime / unitMass, MaxUnitsPerBatch) + carryUnits;
            int batchSize = (int)units;
            carryUnits = units - batchSize;
            return batchSize;
        }
    }
}
