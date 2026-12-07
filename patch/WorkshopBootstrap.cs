using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

namespace CustomizeGeyserPortable
{
    // No game state or upstream settings types: this runs before their singleton is read.
    public static class WorkshopBootstrap
    {
        public const string PackageVersion = "1.0.36.12";
        private const int SettingsVersion = 13;
        private static readonly string[] ExpansionIds = { "petroleum_reservoir_vent", "sleet_wheat_geyser", "pincha_pepper_geyser",
            "mushroom_geyser", "liquid_hydrogen_spring", "liquid_oxygen_spring" };
        private static readonly UTF8Encoding Utf8 = new UTF8Encoding(false, true);

        public sealed class ModDescriptor
        {
            public string Id;
            public string StaticId;
            public string ContentPath;
            public bool Enabled;
        }

        public static void CheckConflicts(string ownPath, IEnumerable<ModDescriptor> mods)
        {
            if (mods == null) throw new InvalidOperationException("Workshop mod list unavailable; configuration was not changed.");
            string own = Path.GetFullPath(ownPath).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
            StringComparison paths = Path.DirectorySeparatorChar == '\\' ? StringComparison.OrdinalIgnoreCase : StringComparison.Ordinal;
            foreach (ModDescriptor mod in mods)
            {
                if (mod == null || !mod.Enabled) continue;
                if (!String.IsNullOrEmpty(mod.ContentPath) && String.Equals(own,
                    Path.GetFullPath(mod.ContentPath).TrimEnd(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar), paths)) continue;
                if (mod.StaticId == "CustomizeGeyser" || mod.Id == "1861107947" || mod.Id == "3829424242" || mod.Id == "CustomizeGeyserComplete")
                    throw new InvalidOperationException("模型修改增强版：请先停用本地副本、原 Customize Geyser 和 More Geysers，再重启游戏。冲突条目: " + mod.Id + ". Disable duplicate local, Customize Geyser, and More Geysers copies, then restart. Configuration was not changed.");
            }
        }

        public static string Prepare(string configPath, string defaultsPath, string manifestPath)
        {
            byte[] defaultsBytes = File.ReadAllBytes(defaultsPath);
            JObject manifest = ReadObject(File.ReadAllBytes(manifestPath));
            if ((int?)manifest["schema_version"] != 1 || (string)manifest["package_version"] != PackageVersion ||
                !String.Equals((string)manifest["default_config_sha256"], Hash(defaultsBytes), StringComparison.OrdinalIgnoreCase))
                throw new InvalidDataException("Workshop defaults/manifest mismatch; please verify the subscribed mod files.");
            JObject defaults = ReadObject(defaultsBytes);
            Dictionary<string, JObject> defaultRows = Rows(defaults);
            JObject defaultWeights = defaults["RNGTable"] as JObject;
            if (defaultRows.Count != 57 || (int?)defaults["Version"] != SettingsVersion || defaultWeights == null ||
                ExpansionIds.Any(id => !defaultRows.ContainsKey(id) || defaultWeights[id] == null) ||
                (bool?)defaults["GenerateFoodGeysers"] != false || (bool?)defaults["GenerateResourceReservoirs"] != false)
                throw new InvalidDataException("Workshop defaults must contain 57 unique geysers at settings version 13, with both expansion generation options disabled.");
            JObject migrations = manifest["animation_migrations"] as JObject;
            if (migrations == null) throw new InvalidDataException("Workshop animation migration manifest is missing.");
            foreach (JProperty entry in migrations.Properties())
            {
                JArray names = entry.Value as JArray;
                if (!defaultRows.ContainsKey(entry.Name) || names == null || names.Any(n => n.Type != JTokenType.String || String.IsNullOrWhiteSpace((string)n)))
                    throw new InvalidDataException("Invalid animation migration manifest.");
            }

            configPath = Path.GetFullPath(configPath);
            if (Directory.Exists(configPath)) throw new IOException("The geyser configuration path is a directory; configuration was not changed.");
            Directory.CreateDirectory(Path.GetDirectoryName(configPath));
            if (!File.Exists(configPath))
            {
                WriteAtomic(configPath, defaultsBytes, null);
                return "created";
            }

            byte[] original = File.ReadAllBytes(configPath);
            JObject existing;
            Dictionary<string, JObject> existingRows;
            try
            {
                existing = ReadObject(original);
                // A future schema may have an entirely different Geysers shape.
                // Reject its version before attempting any version-13 recovery.
                ValidateVersion(existing);
                Canonicalize(existing, defaults.Properties().Select(p => p.Name));
                JArray inputRows = existing["Geysers"] as JArray;
                if (inputRows != null) foreach (JObject row in inputRows.OfType<JObject>())
                    Canonicalize(row, ("id element anim Name Description Disease hash width height DiseaseCount temperature minRatePerCycle maxRatePerCycle maxPressure minIterationLength maxIterationLength minIterationPercent maxIterationPercent minYearLength maxYearLength minYearPercent maxYearPercent IsGeneric shape").Split(' '));
                JArray inputTunings = existing["Tunings"] as JArray;
                if (inputTunings != null) foreach (JObject row in inputTunings.OfType<JObject>())
                    Canonicalize(row, ("id geyser name material originID newElement idHash geyserHash quantity duration massPerCycleModifier temperatureModifier iterationDurationModifier iterationPercentageModifier yearDurationModifier yearPercentageModifier maxPressureModifier").Split(' '));
                existingRows = Rows(existing, true);
                ValidateKnownValues(existing, defaults);
                ValidateInteger(existing["GeyserMorphWorktime"], "GeyserMorphWorktime");
                ValidateOtherLists(existing);
                foreach (KeyValuePair<string, JObject> row in existingRows)
                    ValidateGeyser(row.Value); // Unknown IDs enter the same upstream typed list.
            }
            catch (Exception error)
            {
                if (!(error is JsonException) && !(error is InvalidDataException) && !(error is DecoderFallbackException)) throw;
                WriteAtomic(configPath, defaultsBytes, original);
                return "recovered-invalid-with-backup";
            }

            JObject merged = (JObject)existing.DeepClone();
            FillMissing(merged, defaults, "Geysers");
            JObject mergedWeights = merged["RNGTable"] as JObject;
            if (mergedWeights != null)
                foreach (string id in ExpansionIds)
                    if (mergedWeights.Property(id) == null) mergedWeights.Add(id, defaultWeights[id].DeepClone());
            merged["Version"] = SettingsVersion; // Prevent upstream version migration dropping unknown JSON fields.
            if (merged["Geysers"] == null || merged["Geysers"].Type == JTokenType.Null) merged["Geysers"] = new JArray();
            JArray mergedRows = (JArray)merged["Geysers"];
            Dictionary<string, JObject> byId = Rows(merged);
            foreach (KeyValuePair<string, JObject> row in defaultRows)
            {
                JObject present;
                if (!byId.TryGetValue(row.Key, out present))
                {
                    mergedRows.Add(row.Value.DeepClone());
                    continue;
                }
                FillMissing(present, row.Value, null);
                JArray obsolete = migrations[row.Key] as JArray;
                string current = present["anim"].Type == JTokenType.String ? (string)present["anim"] : null;
                if (obsolete != null && current != null && obsolete.Any(n => String.Equals((string)n, current, StringComparison.Ordinal)))
                    present["anim"] = row.Value["anim"].DeepClone();
            }
            if (JToken.DeepEquals(existing, merged)) return "unchanged";
            WriteAtomic(configPath, Utf8.GetBytes(merged.ToString(Formatting.Indented) + "\n"), original);
            return "merged-with-backup";
        }

        private static JObject ReadObject(byte[] bytes)
        {
            string text = Utf8.GetString(bytes);
            if (text.Length > 0 && text[0] == '\ufeff') text = text.Substring(1);
            using (StringReader source = new StringReader(text))
            using (JsonTextReader reader = new JsonTextReader(source))
            {
                reader.DateParseHandling = DateParseHandling.None;
                JObject result = JObject.Load(reader);
                while (reader.Read()) if (reader.TokenType != JsonToken.Comment) throw new InvalidDataException("Unexpected trailing configuration data.");
                return result;
            }
        }

        private static void ValidateVersion(JObject config)
        {
            var versions = config.Properties().Where(p => String.Equals(p.Name, "Version", StringComparison.OrdinalIgnoreCase)).ToList();
            if (versions.Count > 1) throw new InvalidOperationException("Ambiguous Version aliases; configuration was not changed.");
            JToken version = versions.Count == 0 ? null : versions[0].Value;
            if (version == null || version.Type == JTokenType.Null) return;
            if (version.Type != JTokenType.Integer || (double)version < 0 || (double)version > SettingsVersion)
                throw new InvalidOperationException("Geyser settings were written by an unsupported/future version; configuration was not changed. Restore a compatible backup or update this mod.");
        }

        private static void Canonicalize(JObject value, IEnumerable<string> knownNames)
        {
            foreach (string name in knownNames)
            {
                var matches = value.Properties().Where(p => String.Equals(p.Name, name, StringComparison.OrdinalIgnoreCase)).ToList();
                if (matches.Count > 1) throw new InvalidOperationException("Ambiguous setting aliases for " + name + "; configuration was not changed.");
                if (matches.Count == 1 && matches[0].Name != name)
                {
                    JToken kept = matches[0].Value.DeepClone();
                    matches[0].Remove();
                    value.Add(name, kept);
                }
            }
        }

        private static Dictionary<string, JObject> Rows(JObject config, bool allowMissing = false)
        {
            if (allowMissing && (config["Geysers"] == null || config["Geysers"].Type == JTokenType.Null))
                return new Dictionary<string, JObject>(StringComparer.Ordinal);
            JArray geysers = config["Geysers"] as JArray;
            if (geysers == null) throw new InvalidDataException("Geysers must be an array.");
            var result = new Dictionary<string, JObject>(StringComparer.Ordinal);
            foreach (JToken token in geysers)
            {
                JObject row = token as JObject;
                JToken id = row == null ? null : row["id"];
                if (id == null || id.Type != JTokenType.String || String.IsNullOrWhiteSpace((string)id) || result.ContainsKey((string)id))
                    throw new InvalidDataException("Every geyser needs a unique nonempty string id.");
                result.Add((string)id, row);
            }
            return result;
        }

        private static void ValidateInteger(JToken value, string name)
        {
            if (value == null || value.Type == JTokenType.Null) return;
            if (value.Type != JTokenType.Integer && value.Type != JTokenType.Float) throw new InvalidDataException("Invalid integer setting: " + name);
            double number = (double)value;
            if (Double.IsNaN(number) || number < Int32.MinValue || number > Int32.MaxValue || number != Math.Truncate(number))
                throw new InvalidDataException("Out-of-range or fractional integer setting: " + name);
        }

        private static void ValidateFields(JObject row, string strings, string integers, string singles)
        {
            foreach (string name in strings.Split(' '))
            {
                JToken value = row[name];
                if (value != null && value.Type != JTokenType.Null && value.Type != JTokenType.String) throw new InvalidDataException("Invalid text setting: " + name);
            }
            foreach (string name in integers.Split(' ')) ValidateInteger(row[name], name);
            foreach (string name in singles.Split(' '))
            {
                JToken value = row[name];
                if (value == null || value.Type == JTokenType.Null) continue;
                if (value.Type != JTokenType.Integer && value.Type != JTokenType.Float) throw new InvalidDataException("Invalid float setting: " + name);
                double number = (double)value;
                if (Double.IsNaN(number) || Double.IsInfinity(number) || Math.Abs(number) > Single.MaxValue)
                    throw new InvalidDataException("Non-finite or overflowing float setting: " + name);
            }
        }

        private static void ValidateGeyser(JObject row)
        {
            ValidateFields(row, "id element anim Name Description Disease", "hash width height DiseaseCount",
                "temperature minRatePerCycle maxRatePerCycle maxPressure minIterationLength maxIterationLength minIterationPercent maxIterationPercent minYearLength maxYearLength minYearPercent maxYearPercent");
            JToken generic = row["IsGeneric"];
            if (generic != null && generic.Type != JTokenType.Null && generic.Type != JTokenType.Boolean) throw new InvalidDataException("Invalid IsGeneric flag.");
            JToken shape = row["shape"];
            if (shape == null || shape.Type == JTokenType.Null) return;
            int number;
            if (shape.Type == JTokenType.String && (new[] { "Gas", "Liquid", "Molten" }).Any(n => String.Equals(n, (string)shape, StringComparison.OrdinalIgnoreCase))) return;
            if ((shape.Type == JTokenType.Integer || shape.Type == JTokenType.String) && Int32.TryParse(shape.ToString(), NumberStyles.Integer, CultureInfo.InvariantCulture, out number) && number >= 0 && number <= 2) return;
            throw new InvalidDataException("Invalid geyser shape enum.");
        }

        private static void ValidateOtherLists(JObject config)
        {
            JToken rng = config["RNGTable"];
            if (rng != null && rng.Type != JTokenType.Null)
            {
                JObject weights = rng as JObject;
                if (weights == null) throw new InvalidDataException("RNGTable must be an object.");
                foreach (JProperty weight in weights.Properties())
                {
                    if (weight.Value.Type == JTokenType.Null) throw new InvalidDataException("RNG weight cannot be null.");
                    ValidateInteger(weight.Value, "RNGTable/" + weight.Name);
                }
            }
            JToken tunings = config["Tunings"];
            if (tunings == null || tunings.Type == JTokenType.Null) return;
            JArray list = tunings as JArray;
            if (list == null) throw new InvalidDataException("Tunings must be an array.");
            foreach (JToken tuning in list)
            {
                JObject row = tuning as JObject;
                if (row == null) throw new InvalidDataException("Each tuning must be an object.");
                ValidateFields(row, "id geyser name material originID newElement", "idHash geyserHash",
                    "quantity duration massPerCycleModifier temperatureModifier iterationDurationModifier iterationPercentageModifier yearDurationModifier yearPercentageModifier maxPressureModifier");
            }
        }

        private static void ValidateKnownValues(JObject current, JObject defaults)
        {
            foreach (JProperty property in defaults.Properties())
            {
                if (property.Name == "Geysers" || property.Name == "Version") continue;
                JToken value = current[property.Name];
                if (value == null || value.Type == JTokenType.Null) continue; // Optional upstream properties accept null.
                JTokenType expected = property.Value.Type;
                bool numeric = expected == JTokenType.Integer || expected == JTokenType.Float;
                if (numeric)
                {
                    if (value.Type != JTokenType.Integer && value.Type != JTokenType.Float) throw new InvalidDataException("Invalid numeric setting: " + property.Name);
                    double number = (double)value;
                    if (Double.IsNaN(number) || Double.IsInfinity(number)) throw new InvalidDataException("Non-finite setting: " + property.Name);
                }
                else if (expected != JTokenType.Null && value.Type != expected) throw new InvalidDataException("Invalid setting type: " + property.Name);
            }
        }

        private static void FillMissing(JObject target, JObject defaults, string skip)
        {
            foreach (JProperty property in defaults.Properties())
                if (property.Name != skip && target.Property(property.Name) == null) target.Add(property.Name, property.Value.DeepClone());
        }

        private static string Hash(byte[] bytes)
        {
            using (SHA256 algorithm = SHA256.Create()) return BitConverter.ToString(algorithm.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant();
        }

        private static void WriteAtomic(string path, byte[] replacement, byte[] expectedOriginal)
        {
            string temp = path + ".workshop-" + Guid.NewGuid().ToString("N") + ".tmp";
            try
            {
                using (FileStream stream = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    stream.Write(replacement, 0, replacement.Length);
                    stream.Flush(true);
                }
                if (expectedOriginal == null)
                {
                    File.Move(temp, path); // No overwrite if another process created a file meanwhile.
                    return;
                }
                if (!File.Exists(path) || !File.ReadAllBytes(path).SequenceEqual(expectedOriginal))
                    throw new IOException("Geyser configuration changed concurrently; update was cancelled.");
                string backupDir = Path.Combine(Path.GetDirectoryName(path), "CustomizeGeyserWorkshopBackups");
                Directory.CreateDirectory(backupDir);
                string backup = Path.Combine(backupDir, "CustomizeGeyser-" + System.DateTime.UtcNow.ToString("yyyyMMdd-HHmmss-fffffff", CultureInfo.InvariantCulture) + "-" + Guid.NewGuid().ToString("N") + ".json");
                using (FileStream stream = new FileStream(backup, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                {
                    stream.Write(expectedOriginal, 0, expectedOriginal.Length);
                    stream.Flush(true);
                }
                if (!File.ReadAllBytes(backup).SequenceEqual(expectedOriginal)) throw new IOException("Geyser configuration backup verification failed.");
                // Replace is atomic on the same volume. If unsupported, fail with the old file intact.
                File.Replace(temp, path, null);
            }
            finally
            {
                if (File.Exists(temp)) File.Delete(temp); // Only this invocation's uniquely named temp file.
            }
        }
    }
}
