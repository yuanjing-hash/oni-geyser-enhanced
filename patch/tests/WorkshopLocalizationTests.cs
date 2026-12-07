using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using CustomizeGeyserPortable;
using Newtonsoft.Json.Linq;

// Models the same two APIs consumed by the compiled 766087 helper without starting Unity.
internal static class Localization
{
    internal static string Code;
    public static string GetCurrentLanguageCode() { return Code; }
}

internal static class Strings
{
    internal static readonly Dictionary<string, string> Added = new Dictionary<string, string>();
    public static void Add(params string[] values) { Added[values[0]] = values[1]; }
}

internal static class WorkshopLocalizationTests
{
    private static void Equal(string expected, string actual, string label)
    {
        if (expected != actual)
            throw new InvalidOperationException(label + ": expected '" + expected + "', got '" + actual + "'.");
    }

    private static void AssertEnglish(string localized)
    {
        if (String.IsNullOrEmpty(localized) || Regex.IsMatch(localized, @"\p{IsCJKUnifiedIdeographs}"))
            throw new InvalidOperationException("Expected English display text: " + localized);
    }

    private static string Register(string id, string field, string original)
    {
        string key = "STRINGS.CREATURES.SPECIES.GEYSER." + id.ToUpperInvariant() + "." + field;
        WorkshopLocalization.AddLocalizedGeyserStrings(new[] { key, original });
        return Strings.Added[key];
    }

    public static void Main(string[] args)
    {
        Localization.Code = "en";
        string[] englishCatalog = File.ReadAllLines(args[2]);
        if (englishCatalog.Length != 71)
            throw new InvalidOperationException("Expected 70 English picker entries.");
        for (int index = 1; index < englishCatalog.Length; index++)
        {
            string[] row = englishCatalog[index].Split('\t');
            AssertEnglish(row[1]);
            Equal("[" + index + "/70] " + row[1],
                MorphLabels.Format("geyser_" + row[0], "fallback", index - 1, 70), row[0]);
        }
        foreach (string value in new[] { "zh", "zh_klei", "zh-CN", "ZH-tw" })
        {
            Localization.Code = value;
            Equal("[1/69] 低温蒸汽喷孔", MorphLabels.Format("GeyserGeneric_steam", "fallback", 0, 69), value);
            Equal("[70/70] 热气裂缝", MorphLabels.Format("geyser_UnderwaterVent", "fallback", 69, 70), value);
            Equal("地图生成", WorkshopLocalization.Text("地图生成", "World Generation"), value);
        }
        foreach (string value in new[] { null, "", "en", "en-US", "ko_klei", "zhother" })
        {
            Localization.Code = value;
            Equal("[1/69] Cool Steam Vent", MorphLabels.Format("GeyserGeneric_steam", "fallback", 0, 69), value);
            Equal("World Generation", WorkshopLocalization.Text("地图生成", "World Generation"), value);
        }

        int checkedDefinitions = 0;
        foreach (string file in new[] { args[0], args[1] })
            foreach (JObject row in (JArray)JObject.Parse(File.ReadAllText(file))["Geysers"])
            {
                string id = (string)row["id"];
                foreach (string field in new[] { "Name", "Description" })
                {
                    string original = (string)row[field];
                    string key = field == "Name" ? "NAME" : "DESC";
                    Localization.Code = "zh_klei";
                    Equal(original, Register(id, key, original), id + " Chinese " + field);
                    Localization.Code = "en";
                    string english = Register(id, key, original);
                    AssertEnglish(english);
                    if (Regex.IsMatch(original, "<link=") && !Regex.IsMatch(english, "<link="))
                        throw new InvalidOperationException("Missing linked entry for " + id + " " + field);
                }
                checkedDefinitions++;
            }
        if (checkedDefinitions != 57)
            throw new InvalidOperationException("Expected 57 configurable bilingual definitions.");

        const string customName = "<link=\"EXAMPLE\">自订别名</link>";
        const string customDescription = "这个玩家自己写的说明";
        Equal(customName, Register("sleet_wheat_geyser", "NAME", customName), "custom name");
        Equal(customDescription, Register("sleet_wheat_geyser", "DESC", customDescription), "custom description");
        Equal("[1/69] 自订别名", MorphLabels.Format("sleet_wheat_geyser", "fallback", 0, 69), "custom picker name");
        Equal(customName, Register("custom_unlisted", "NAME", customName), "unlisted custom name");
        Equal("[1/69] 玩家别名", MorphLabels.Format("unregistered", "玩家别名", 0, 69), "unregistered picker fallback");

        Console.WriteLine("PASS 70 localized picker names, native locale routing, 57 bilingual defaults, preserved player strings and saved ID prefixes.");
    }
}
