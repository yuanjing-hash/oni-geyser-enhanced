using System;
using System.Collections.Generic;
using System.Collections;
using System.Reflection;

namespace CustomizeGeyserPortable
{
    // Names are tied to stable prefab IDs. Duplicate names retain their base temperatures.
    public static class MorphLabels
    {
        private static bool audited;
        private static readonly Dictionary<string, string> Names = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            { "steam", "低温蒸汽喷孔" },
            { "hot_steam", "蒸汽喷孔" },
            { "hot_water", "清水泉" },
            { "slush_water", "低温泥浆泉" },
            { "filthy_water", "污水泉" },
            { "slush_salt_water", "低温盐泥泉" },
            { "salt_water", "盐水泉" },
            { "small_volcano", "小型火山" },
            { "big_volcano", "火山" },
            { "liquid_co2", "二氧化碳泉" },
            { "hot_co2", "二氧化碳喷孔" },
            { "hot_hydrogen", "氢气喷孔" },
            { "hot_po2", "高温污氧喷孔" },
            { "slimy_po2", "含菌污氧喷孔" },
            { "chlorine_gas", "氯气喷孔" },
            { "chlorine_gas_cool", "低温氯气喷孔" },
            { "methane", "天然气喷孔" },
            { "molten_copper", "铜火山" },
            { "molten_iron", "铁火山" },
            { "molten_gold", "金火山" },
            { "molten_aluminum", "铝火山" },
            { "molten_tungsten", "钨火山" },
            { "molten_niobium", "铌火山" },
            { "molten_cobalt", "钴火山" },
            { "oil_drip", "渗油裂缝" },
            { "liquid_sulfur", "液硫泉" },
            { "murky_brine", "污染浓盐泉" },
            { "glass_volcano", "玻璃火山（1526.85℃）" },
            { "lead_volcano", "铅火山" },
            { "salt_volcano", "盐火山" },
            { "carbon_volcano", "碳火山" },
            { "steel_volcano", "钢火山（3444.75℃）" },
            { "iridium_volcano", "铱火山" },
            { "zinc_volcano", "锌火山" },
            { "nickel_volcano", "镍火山" },
            { "phosphorus_spring", "磷泉" },
            { "sucrose_spring", "蔗糖泉" },
            { "super_coolant_spring", "超级冷却液泉" },
            { "room_temp_water_spring", "清水温泉" },
            { "liquid_methane_spring", "液态甲烷泉" },
            { "sour_gas_vent", "高硫天然气喷孔" },
            { "room_temp_salt_water_spring", "盐水温泉" },
            { "room_temp_brine_spring", "浓盐水温泉" },
            { "hot_ethanol_vent", "高温乙醇喷孔" },
            { "oxygen_vent", "氧气喷孔" },
            { "sucrose_volcano", "蔗糖火山" },
            { "uranium_volcano", "铀火山" },
            { "molten_steel", "钢火山（2500℃）" },
            { "molten_glass", "玻璃火山（2000℃）" },
            { "liquid_coolant", "超级冷却剂泉" },
            { "liquid_ethanol", "乙醇泉" },
            { "petroleum_reservoir_vent", "自喷储石油石" },
            { "sleet_wheat_geyser", "冰霜小麦粒泉" },
            { "pincha_pepper_geyser", "针椒泉" },
            { "mushroom_geyser", "蘑菇泉" },
            { "liquid_hydrogen_spring", "液氢泉" },
            { "liquid_oxygen_spring", "液氧泉" },
            { "SmallReefGeyser", "潮汐泉" },
            { "UnderwaterVent", "热气裂缝" },
        };

        public static string Normalize(string id)
        {
            if (String.IsNullOrEmpty(id)) return String.Empty;
            if (id.StartsWith("GeyserGeneric_", StringComparison.Ordinal)) return id.Substring(14);
            if (id.StartsWith("geyser_", StringComparison.Ordinal)) return id.Substring(7);
            return id;
        }

        internal static void Register(string id, string name)
        {
            Names[id] = name;
        }

        public static string Format(string id, string fallback, int index, int count)
        {
#if WORKSHOP
            string name = GetName(id, fallback, WorkshopLocalization.IsChinese);
#else
            string name = GetName(id, fallback, true);
#endif
            return "[" + (index + 1) + "/" + count + "] " + name;
        }

        internal static string GetName(string id, string fallback, bool chinese)
        {
            string normalized = Normalize(id);
            string name;
#if WORKSHOP
            if (WorkshopLocalization.TryGetCustomPickerName(normalized, out name) && !String.IsNullOrEmpty(name))
                return name;
            if (!chinese)
                name = WorkshopLocalization.EnglishName(normalized, fallback);
            else
#endif
            if (!Names.TryGetValue(normalized, out name))
                name = fallback;
            return String.IsNullOrEmpty(name) ? normalized : name;
        }

        // Called after the first loaded geyser initializes. This observes game state only.
        public static void Audit(object morph)
        {
            if (audited) return;
            audited = true;
            try
            {
                const BindingFlags flags = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static;
                Type info = morph.GetType().Assembly.GetType("CustomizeGeyser.GeyserInfo", true);
                IList types = (IList)info.GetProperty("GeyserTypes", flags).GetValue(null, null);
                Type assets = Type.GetType("Assets, Assembly-CSharp", true);
                MethodInfo getPrefab = null;
                foreach (MethodInfo method in assets.GetMethods(flags))
                {
                    if (method.Name == "GetPrefab" && method.GetParameters().Length == 1 &&
                        method.GetParameters()[0].ParameterType.Name == "Tag")
                    {
                        getPrefab = method;
                        break;
                    }
                }
                if (getPrefab == null) throw new MissingMethodException("Assets.GetPrefab(Tag)");
                Type tagType = getPrefab.GetParameters()[0].ParameterType;
                int translated = 0;
                int prefabs = 0;
                HashSet<string> unique = new HashSet<string>(StringComparer.Ordinal);
                for (int index = 0; index < types.Count; index++)
                {
                    object type = types[index];
                    string id = Normalize((string)type.GetType().GetField("id").GetValue(type));
                    object tag = Activator.CreateInstance(tagType, new object[] { "GeyserGeneric_" + id });
                    object prefab = getPrefab.Invoke(null, new object[] { tag });
                    if (prefab != null) prefabs++;
                    if (Names.ContainsKey(id)) translated++;
                    unique.Add(id);
                    Log("TYPE " + id + " " + Format(id, id, index, types.Count) + " prefab=" + (prefab != null));
                }
                Log("AUDIT registered=" + types.Count + " unique=" + unique.Count + " chinese=" + translated + " prefabs=" + prefabs);
            }
            catch (Exception error)
            {
                Log("AUDIT ERROR " + error);
            }
        }

        private static void Log(string message)
        {
            string line = "[CustomizeGeyserPortable] " + message;
            Type debug = Type.GetType("UnityEngine.Debug, UnityEngine.CoreModule");
            if (debug == null) Console.WriteLine(line);
            else debug.GetMethod("Log", new Type[] { typeof(object) }).Invoke(null, new object[] { line });
        }
    }
}
