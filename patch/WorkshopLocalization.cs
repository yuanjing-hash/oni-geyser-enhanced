using System;
using System.Collections.Generic;
using System.IO;
using System.Text.RegularExpressions;
using Newtonsoft.Json.Linq;

namespace CustomizeGeyserPortable
{
    public static class WorkshopLocalization
    {
        private const string SpeciesPrefix = "STRINGS.CREATURES.SPECIES.GEYSER.";
        private const string ResourcePrefix = "CustomizeGeyser.";

        private static readonly Lazy<Dictionary<string, string>> Names =
            new Lazy<Dictionary<string, string>>(() => ReadTable("geyser-names-en.tsv"));
        private static readonly Lazy<Dictionary<string, string>> Descriptions =
            new Lazy<Dictionary<string, string>>(() => ReadTable("geyser-descriptions-en.tsv"));
        private static readonly Lazy<Dictionary<string, JObject>> PackagedDefaults =
            new Lazy<Dictionary<string, JObject>>(ReadPackagedDefaults);
        private static readonly Dictionary<string, string> CustomPickerNames =
            new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);

        internal static bool IsChinese
        {
            get { return IsChineseCode(Localization.GetCurrentLanguageCode()); }
        }

        internal static bool IsChineseCode(string code)
        {
            return code != null && (String.Equals(code, "zh", StringComparison.OrdinalIgnoreCase) ||
                code.StartsWith("zh-", StringComparison.OrdinalIgnoreCase) ||
                code.StartsWith("zh_", StringComparison.OrdinalIgnoreCase));
        }

        internal static string Text(string chinese, string english)
        {
            return IsChinese ? chinese : english;
        }

        internal static string EnglishName(string id, string fallback)
        {
            string name;
            return Names.Value.TryGetValue(id, out name) ? name : fallback;
        }

        internal static bool TryGetCustomPickerName(string id, out string name)
        {
            return CustomPickerNames.TryGetValue(id, out name);
        }

        // Replaces the two upstream registration calls for newly configured species.
        // Leave the saved settings and the native game's species strings untouched.
        public static void AddLocalizedGeyserStrings(string[] keyAndText)
        {
            string key = keyAndText[0];
            int separator = key.LastIndexOf('.');
            if (separator > SpeciesPrefix.Length && key.StartsWith(SpeciesPrefix, StringComparison.Ordinal))
            {
                string id = key.Substring(SpeciesPrefix.Length, separator - SpeciesPrefix.Length);
                bool isName = key.EndsWith(".NAME", StringComparison.Ordinal);
                string original = keyAndText[1];
                keyAndText[1] = LocalizeConfiguredText(id, isName, original, Localization.GetCurrentLanguageCode());
            }

            Strings.Add(keyAndText);
        }

        private static string LocalizeConfiguredText(string id, bool isName, string original, string languageCode)
        {
            if (!MatchesPackagedText(id, isName ? "Name" : "Description", original))
            {
                if (isName && !String.IsNullOrEmpty(original))
                    CustomPickerNames[id] = Regex.Replace(original, "<[^>]+>", String.Empty);
                return original;
            }
            return IsChineseCode(languageCode) ? original : EnglishPackagedText(id, isName, original);
        }

        private static bool MatchesPackagedText(string id, string field, string original)
        {
            JObject row;
            return PackagedDefaults.Value.TryGetValue(id, out row) &&
                String.Equals(original, (string)row[field], StringComparison.Ordinal);
        }

        private static string EnglishPackagedText(string id, bool isName, string original)
        {
            if (!isName)
            {
                string description;
                return Descriptions.Value.TryGetValue(id, out description) ? description : original;
            }

            string name = EnglishName(id, original);
            // Keep the link target if the bundled name is an in-game encyclopedia link.
            if (original.StartsWith("<link=", StringComparison.Ordinal) && original.EndsWith("</link>", StringComparison.Ordinal))
                return original.Substring(0, original.IndexOf('>') + 1) + name + "</link>";
            return name;
        }

        private static Dictionary<string, JObject> ReadPackagedDefaults()
        {
            var result = new Dictionary<string, JObject>(StringComparer.OrdinalIgnoreCase);
            foreach (string filename in new[] { "CustomizeGeyser.json", "expansion-geysers.json" })
                using (var stream = typeof(WorkshopLocalization).Assembly.GetManifestResourceStream(ResourcePrefix + filename))
                using (var reader = new StreamReader(stream))
                    foreach (JObject row in (JArray)JObject.Parse(reader.ReadToEnd())["Geysers"])
                        result.Add((string)row["id"], row);
            return result;
        }

        private static Dictionary<string, string> ReadTable(string filename)
        {
            var result = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase);
            using (var stream = typeof(WorkshopLocalization).Assembly.GetManifestResourceStream(ResourcePrefix + filename))
            using (var reader = new StreamReader(stream))
            {
                reader.ReadLine(); // Column headings.
                string line;
                while ((line = reader.ReadLine()) != null)
                {
                    int separator = line.IndexOf('\t');
                    result.Add(line.Substring(0, separator), line.Substring(separator + 1));
                }
            }
            return result;
        }
    }
}
