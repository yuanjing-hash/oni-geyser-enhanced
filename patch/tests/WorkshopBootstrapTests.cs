using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using CustomizeGeyserPortable;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;

internal static class WorkshopBootstrapTests
{
    private static int assertions;
    private static string root, defaultsFile, manifestFile;
    private static JObject defaults, manifest;
    private static void Assert(bool value, string message) { assertions++; if (!value) throw new Exception(message); }
    private static string Hash(byte[] bytes) { using (var sha = SHA256.Create()) return BitConverter.ToString(sha.ComputeHash(bytes)).Replace("-", "").ToLowerInvariant(); }
    private static void Write(string path, JObject value) { Directory.CreateDirectory(Path.GetDirectoryName(path)); File.WriteAllText(path, value.ToString(Formatting.Indented), new UTF8Encoding(false)); }
    private static string Config(string name) { string folder = Path.Combine(root, name); Directory.CreateDirectory(folder); return Path.Combine(folder, "CustomizeGeyser.json"); }
    private static JObject Read(string path) { return JObject.Parse(File.ReadAllText(path)); }
    private static JObject Obj(params object[] pairs) { var value = new JObject(); for (int i=0; i<pairs.Length; i+=2) value.Add(new JProperty((string)pairs[i], pairs[i+1])); return value; }
    private static void Fails(Action action, string message)
    {
        bool failed = false;
        try { action(); } catch (InvalidDataException) { failed = true; } catch (IOException) { failed = true; } catch (InvalidOperationException) { failed = true; }
        Assert(failed, message);
    }
    private static string Prepare(string config) { return WorkshopBootstrap.Prepare(config, defaultsFile, manifestFile); }
    private static string[] Backups(string config)
    {
        string path = Path.Combine(Path.GetDirectoryName(config), "CustomizeGeyserWorkshopBackups");
        return Directory.Exists(path) ? Directory.GetFiles(path, "*.json") : new string[0];
    }

    public static int Main(string[] args)
    {
        try
        {
            root = Path.GetFullPath(args[2]);
            defaults = Read(args[0]);
            JObject canonical = Read(args[1]);
            byte[] bytes = File.ReadAllBytes(args[0]);
            defaultsFile = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "defaults", "CustomizeGeyser.json");
            manifestFile = Path.Combine(Path.GetDirectoryName(defaultsFile), "workshop-manifest.json");
            Directory.CreateDirectory(Path.GetDirectoryName(defaultsFile));
            File.WriteAllBytes(defaultsFile, bytes);
            JObject animations = new JObject();
            foreach (JObject row in (JArray)canonical["Geysers"])
            {
                JObject current = ((JArray)defaults["Geysers"]).OfType<JObject>().Single(r => (string)r["id"] == (string)row["id"]);
                if ((string)row["anim"] != (string)current["anim"]) animations[(string)row["id"]] = new JArray((string)row["anim"]);
            }
            manifest = Obj("schema_version", 1, "package_version", WorkshopBootstrap.PackageVersion,
                "default_config_sha256", Hash(bytes), "animation_migrations", animations);
            Write(manifestFile, manifest);

            string fresh = Config("new");
            Assert(Prepare(fresh) == "created", "New subscription initializes defaults.");
            Assert(File.ReadAllBytes(fresh).SequenceEqual(bytes), "New subscriber gets the exact final built config.");
            Assert(((JArray)Read(fresh)["Geysers"]).Count == 57, "All 57 definitions are present.");
            Assert(!(bool)Read(fresh)["GenerateFoodGeysers"] && !(bool)Read(fresh)["GenerateResourceReservoirs"], "New worldgen groups start disabled.");
            Assert(Prepare(fresh) == "unchanged" && Backups(fresh).Length == 0, "Repeated boot writes no backup/config.");

            string custom = Config("custom");
            JObject customData = (JObject)defaults.DeepClone();
            JObject first = (JObject)((JArray)customData["Geysers"])[0];
            first["minRatePerCycle"] = 123.45;
            first["minYearPercent"] = 0.123;
            first["anim"] = "other_author_custom_kanim";
            first["future_property"] = Obj("keep", true);
            customData["Enabled"] = false;
            customData["MyCustomRoot"] = new JArray(1,2,3);
            ((JArray)customData["Geysers"]).Add(Obj("id", "private_user_type", "element", "Water"));
            Write(custom, customData);
            byte[] customBytes = File.ReadAllBytes(custom);
            Assert(Prepare(custom) == "unchanged", "Valid customized complete config stays unchanged.");
            Assert(File.ReadAllBytes(custom).SequenceEqual(customBytes), "Custom settings and unknown fields survive byte-for-byte.");

            string partial = Config("partial");
            JObject subset = Obj("Version", 12, "Enabled", false, "CustomFlag", "retained",
                "Geysers", new JArray(Obj("id", "steam", "minRatePerCycle", 123.45, "CustomRow", 42)));
            Write(partial, subset);
            byte[] oldPartial = File.ReadAllBytes(partial);
            Assert(Prepare(partial) == "merged-with-backup", "Partial older configs are completed.");
            JObject completed = Read(partial);
            Assert((int)completed["Version"] == 13 && (string)completed["CustomFlag"] == "retained" && !(bool)completed["Enabled"], "Version-normalization preserves user root values.");
            JObject retained = (JObject)((JArray)completed["Geysers"])[0];
            Assert((double)retained["minRatePerCycle"] == 123.45 && (int)retained["CustomRow"] == 42, "User per-type values survive merge.");
            Assert(((JArray)completed["Geysers"]).Count == 57, "Missing IDs appended.");
            Assert(Backups(partial).Length == 1 && File.ReadAllBytes(Backups(partial)[0]).SequenceEqual(oldPartial), "Exact original retained in backup.");
            byte[] completedBytes = File.ReadAllBytes(partial);
            Assert(Prepare(partial) == "unchanged" && Backups(partial).Length == 1 && File.ReadAllBytes(partial).SequenceEqual(completedBytes), "Migration is idempotent without rate rescaling.");
            foreach (bool includeNull in new[] { false, true })
            {
                string sparse = Config(includeNull ? "null-list" : "missing-list");
                JObject sparseData = Obj("Version", 13, "Enabled", false, "CustomKey", Obj("retain", 1));
                if (includeNull) sparseData["Geysers"] = JValue.CreateNull();
                Write(sparse, sparseData);
                Assert(Prepare(sparse) == "merged-with-backup", "Sparse valid settings merge without reset.");
                JObject filled = Read(sparse);
                Assert(!(bool)filled["Enabled"] && (int)filled["CustomKey"]["retain"] == 1 && ((JArray)filled["Geysers"]).Count==57, "Missing/null geyser list preserves custom root values.");
            }

            string mapOptions = Config("map-options");
            Write(mapOptions, Obj("Version", 13, "GenerateFoodGeysers", true, "RNGTable", Obj("steam", 7, "mushroom_geyser", 3)));
            Assert(Prepare(mapOptions) == "merged-with-backup", "Existing options receive missing expanded map settings.");
            JObject mapSettings = Read(mapOptions);
            Assert((bool)mapSettings["GenerateFoodGeysers"] && !(bool)mapSettings["GenerateResourceReservoirs"], "The two worldgen categories are independent.");
            Assert((int)mapSettings["RNGTable"]["steam"] == 7 && (int)mapSettings["RNGTable"]["mushroom_geyser"] == 3 &&
                   (int)mapSettings["RNGTable"]["sleet_wheat_geyser"] == 1 && (int)mapSettings["RNGTable"]["liquid_oxygen_spring"] == 0,
                   "Stored weights are preserved and new per-type defaults are seeded.");

            string historical = Config("historical-art");
            Write(historical, canonical);
            Assert(Prepare(historical) == "merged-with-backup", "Known borrowed animation references migrate.");
            Assert(JToken.DeepEquals(Read(historical), defaults), "Known art references and new rows migrate to final defaults.");

            string damaged = Config("corrupt");
            byte[] broken = Encoding.UTF8.GetBytes("{\"Geysers\": [\"broken\" // truncated");
            File.WriteAllBytes(damaged, broken);
            Assert(Prepare(damaged) == "recovered-invalid-with-backup", "Corrupt JSON recovers from bundled config.");
            Assert(File.ReadAllBytes(Backups(damaged).Single()).SequenceEqual(broken), "Corrupt bytes preserved exactly.");
            Assert(File.ReadAllBytes(damaged).SequenceEqual(bytes), "Corrupt recovery uses exact defaults.");
            Assert(Prepare(damaged) == "unchanged" && Backups(damaged).Length == 1, "Recovery does not repeat each boot.");

            string duplicates = Config("duplicate-id");
            JObject duplicateData = (JObject)defaults.DeepClone();
            ((JArray)duplicateData["Geysers"]).Add(((JArray)duplicateData["Geysers"])[0].DeepClone());
            Write(duplicates, duplicateData);
            Assert(Prepare(duplicates) == "recovered-invalid-with-backup" && Backups(duplicates).Length == 1, "Duplicate-ID config is backed up before recovery.");
            string badType = Config("bad-type");
            JObject badData = (JObject)defaults.DeepClone();
            ((JArray)badData["Geysers"])[0]["minRatePerCycle"] = "not-a-number";
            Write(badType, badData);
            Assert(Prepare(badType) == "recovered-invalid-with-backup", "Wrong known field type is handled before upstream deserialization.");

            string future = Config("future");
            JObject futureData = (JObject)defaults.DeepClone(); futureData["Version"] = 99;
            Write(future, futureData); byte[] futureBytes = File.ReadAllBytes(future);
            Fails(() => Prepare(future), "Future configuration must not be silently downgraded.");
            Assert(File.ReadAllBytes(future).SequenceEqual(futureBytes) && Backups(future).Length == 0, "Future version remains intact.");
            futureData["Geysers"] = new JObject(); Write(future, futureData); futureBytes=File.ReadAllBytes(future);
            Fails(() => Prepare(future), "Future schemas must be rejected before current-schema validation.");
            Assert(File.ReadAllBytes(future).SequenceEqual(futureBytes) && Backups(future).Length==0, "Future schema shape is not mistaken for corruption.");
            string lowerFuture=Config("lower-future");
            Write(lowerFuture,Obj("version",99,"geysers",new JObject())); byte[] lowerFutureBytes=File.ReadAllBytes(lowerFuture);
            Fails(()=>Prepare(lowerFuture),"Case-insensitive future version is rejected before migration.");
            Assert(File.ReadAllBytes(lowerFuture).SequenceEqual(lowerFutureBytes),"Lowercase future config remains intact.");
            string lower=Config("lower-valid");
            Write(lower,Obj("version",12,"enabled",false,"geysers",new JArray(Obj("ID","steam","minratepercycle",12.5,"NAME","custom")),"keep",7));
            Assert(Prepare(lower)=="merged-with-backup","Case-insensitive valid settings merge.");
            JObject lowerResult=Read(lower); JObject lowerRow=(JObject)((JArray)lowerResult["Geysers"])[0];
            Assert(!(bool)lowerResult["Enabled"] && (int)lowerResult["keep"]==7 && (double)lowerRow["minRatePerCycle"]==12.5 && (string)lowerRow["Name"]=="custom","Lowercase root and row values survive.");
            string alias=Config("duplicate-alias");
            Write(alias,Obj("Version",13,"version",99,"Geysers",new JArray())); byte[] aliasBytes=File.ReadAllBytes(alias);
            Fails(()=>Prepare(alias),"Ambiguous known aliases fail safely.");
            Assert(File.ReadAllBytes(alias).SequenceEqual(aliasBytes),"Ambiguous aliases leave config untouched.");

            var invalidRows = new[] {
                Obj("id", "steam", "shape", "NotARealShape"),
                Obj("id", "steam", "width", 2.5),
                Obj("id", "steam", "DiseaseCount", 3000000000L),
                Obj("id", "unknown_custom", "minRatePerCycle", "bad"),
                Obj("id", "unknown_custom", "temperature", 1e100)
            };
            for (int i=0;i<invalidRows.Length;i++)
            {
                string invalid = Config("typed-invalid-"+i);
                Write(invalid, Obj("Version", 13, "Geysers", new JArray(invalidRows[i])));
                Assert(Prepare(invalid)=="recovered-invalid-with-backup", "Invalid typed geyser is backed up and recovered: "+i);
            }
            foreach (string field in new[] { "RNGTable", "Tunings" })
            {
                string invalid=Config("nested-invalid-"+field);
                JObject nested=(JObject)defaults.DeepClone();
                nested[field]=field=="RNGTable" ? (JToken)Obj("steam", "invalid") : new JArray(Obj("geyser","steam","quantity",1e100));
                Write(invalid,nested);
                Assert(Prepare(invalid)=="recovered-invalid-with-backup", "Invalid nested settings are handled: "+field);
            }

            string badBackup = Config("blocked-backup");
            File.WriteAllBytes(badBackup, broken);
            File.WriteAllText(Path.Combine(Path.GetDirectoryName(badBackup), "CustomizeGeyserWorkshopBackups"), "occupied");
            Fails(() => Prepare(badBackup), "Failed backup must abort replacement.");
            Assert(File.ReadAllBytes(badBackup).SequenceEqual(broken), "Failed backup preserves original.");
            Assert(Directory.GetFiles(Path.GetDirectoryName(badBackup), "*.tmp").Length == 0, "Only owned temp files cleaned after failure.");

            JObject tampered = (JObject)manifest.DeepClone(); tampered["default_config_sha256"] = "bad"; Write(manifestFile, tampered);
            string absent = Config("bad-defaults");
            Fails(() => Prepare(absent), "Stale defaults hash must fail.");
            Assert(!File.Exists(absent), "Invalid bundled defaults must not create global config.");
            Write(manifestFile, manifest);

            string own = AppDomain.CurrentDomain.BaseDirectory;
            WorkshopBootstrap.CheckConflicts(own, new[] { new WorkshopBootstrap.ModDescriptor { Id="own", StaticId="CustomizeGeyser", ContentPath=own, Enabled=true },
                new WorkshopBootstrap.ModDescriptor { Id="1861107947", ContentPath=Path.Combine(root,"old"), Enabled=false } });
            Assert(true, "Self and inactive predecessor are allowed.");
            foreach (string id in new[] { "1861107947", "3829424242", "CustomizeGeyserComplete", "other-customize-copy" })
                Fails(() => WorkshopBootstrap.CheckConflicts(own, new[] { new WorkshopBootstrap.ModDescriptor { Id=id, StaticId="CustomizeGeyser", ContentPath=Path.Combine(root,id), Enabled=true } }), "Active duplicate must be rejected: "+id);

            string entryRoot = Path.Combine(root, "entry-flow");
            Global.Instance = new Global { modManager = new KMod.Manager() };
            Global.Instance.modManager.mods.Add(new KMod.Mod { label = new KMod.Label { id="own" }, staticID="CustomizeGeyser", ContentPath=own, ActiveDlcEnabled=true });
            Global.Instance.modManager.mods.Add(new KMod.Mod { label = new KMod.Label { id="3829424242" }, ContentPath=Path.Combine(root,"conflict"), ActiveDlcEnabled=true });
            Fails(() => WorkshopEntry.Ensure(entryRoot), "Game adapter rejects active-DLC conflict.");
            Assert(!File.Exists(Path.Combine(entryRoot,"mods","CustomizeGeyser.json")), "Conflict blocks writes before bootstrap.");
            Global.Instance.modManager.mods[1].ActiveDlcEnabled=false;
            WorkshopEntry.Ensure(entryRoot);
            Assert(File.ReadAllBytes(Path.Combine(entryRoot,"mods","CustomizeGeyser.json")).SequenceEqual(bytes), "Game adapter uses physical bundled root and explicit fixture game root.");
            Assert(UnityEngine.Debug.Messages.Count==1, "Successful bootstrap emits one bounded diagnostic.");
            Global.Instance=null;
            Fails(() => WorkshopEntry.Ensure(Path.Combine(root,"missing-context")), "Absent mod loader context fails without writing.");
            Assert(!Directory.Exists(Path.Combine(root,"missing-context")), "Missing loader context preserves filesystem.");
            Console.WriteLine("PASS " + assertions + " Workshop bootstrap/configuration/conflict assertions using isolated fixtures.");
            return 0;
        }
        catch (Exception error) { Console.Error.WriteLine(error); return 1; }
    }
}
